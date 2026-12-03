#!/usr/local/munkireport/munkireport-python3

import subprocess
import os
import plistlib
import re
import json
import pwd

# Full brew info dump per formula. Off: keep structured fields only (name, version, outdated, …).
INCLUDE_BREW_JSON = False

def attach_brew_json(bottle, raw):
    """Keep the dump in code; attach only when INCLUDE_BREW_JSON is True."""
    if INCLUDE_BREW_JSON:
        bottle['brew_json'] = raw
    return bottle

def developer_dir_has_clang():
    """True only if the selected developer dir already has clang.

    Do not call xcrun, xcodebuild, or /usr/bin/clang — those shims can show
    the Command Line Tools install popup. xcode-select -p does not.
    """
    try:
        proc = subprocess.run(
            ['/usr/bin/xcode-select', '-p'],
            capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if proc.returncode != 0:
        return False
    dev = (proc.stdout or '').strip()
    if not dev or not os.path.isdir(dev):
        return False
    # CLT: <dev>/usr/bin/clang  Xcode.app: toolchain clang (not Developer/usr/bin)
    for clang in (
        os.path.join(dev, 'usr', 'bin', 'clang'),
        os.path.join(dev, 'Toolchains', 'XcodeDefault.xctoolchain', 'usr', 'bin', 'clang'),
    ):
        if os.path.isfile(clang) and os.access(clang, os.X_OK):
            return True
    return False

def create_basic_packages_data(packages, cachedir):
    """Name-only rows when Cellar receipts are unavailable. Do not invent desc/version."""
    result = []
    for package in packages:
        name = package.strip()
        if not name:
            continue
        row = {
            'name': name,
            'full_name': name,
        }
        attach_brew_json(row, json.dumps({'name': name, 'fallback': True}))
        result.append(row)
    return result

def cellar_directories(brew):
    """Cellar paths from the brew binary location. Do not call brew (license/API can fail)."""
    dirs = []
    if brew:
        prefix = os.path.dirname(os.path.dirname(os.path.abspath(brew)))
        dirs.append(os.path.join(prefix, 'Cellar'))
    for path in ('/opt/homebrew/Cellar', '/usr/local/Cellar'):
        if path not in dirs:
            dirs.append(path)
    return [d for d in dirs if os.path.isdir(d)]

def bottle_from_keg(name, pkg_dir, prefix):
    """Build one package dict from Cellar/<name>/<version>/INSTALL_RECEIPT.json."""
    try:
        version_dirs = [
            d for d in os.listdir(pkg_dir)
            if not d.startswith('.') and os.path.isdir(os.path.join(pkg_dir, d))
        ]
    except OSError:
        return None
    if not version_dirs:
        return None

    linked = None
    opt_link = os.path.join(prefix, 'opt', name)
    try:
        if os.path.islink(opt_link):
            linked = os.path.basename(os.path.realpath(opt_link))
    except OSError:
        pass

    chosen = linked if linked in version_dirs else sorted(version_dirs)[-1]
    bottle = {
        'name': name,
        'full_name': name,
        'installed_version': chosen,
        'installed_versions': ', '.join(sorted(version_dirs)),
        'linked_keg': linked if linked else chosen,
    }
    attach_brew_json(bottle, json.dumps({'name': name, 'fallback': 'cellar'}))

    receipt_path = os.path.join(pkg_dir, chosen, 'INSTALL_RECEIPT.json')
    receipt = {}
    try:
        with open(receipt_path, 'r') as f:
            receipt = json.load(f)
    except (IOError, ValueError, json.JSONDecodeError):
        receipt = {}

    if receipt.get('aliases'):
        bottle['aliases'] = ', '.join(receipt['aliases'])
    if receipt.get('used_options'):
        bottle['used_options'] = ', '.join(receipt['used_options'])
    if 'built_as_bottle' in receipt:
        bottle['built_as_bottle'] = to_bool(receipt['built_as_bottle'])
    if 'poured_from_bottle' in receipt:
        bottle['poured_from_bottle'] = to_bool(receipt['poured_from_bottle'])
    if 'installed_as_dependency' in receipt:
        bottle['installed_as_dependency'] = to_bool(receipt['installed_as_dependency'])
    if 'installed_on_request' in receipt:
        bottle['installed_on_request'] = to_bool(receipt['installed_on_request'])
    if receipt.get('time') is not None:
        bottle['install_time'] = receipt['time']

    versions = (receipt.get('source') or {}).get('versions') or {}
    if versions.get('stable'):
        bottle['versions_stable'] = versions['stable']

    dep_names = []
    for dep in (receipt.get('runtime_dependencies') or []):
        if isinstance(dep, dict) and dep.get('full_name'):
            dep_names.append(dep['full_name'])
        elif isinstance(dep, str):
            dep_names.append(dep)
    if dep_names:
        bottle['runtime_dependencies'] = ', '.join(dep_names)

    return bottle

def packages_from_cellar(brew):
    """Installed formulae from Cellar receipts. No desc (tab hides empty fields)."""
    result = []
    seen = set()
    for cellar in cellar_directories(brew):
        prefix = os.path.dirname(cellar)
        try:
            names = os.listdir(cellar)
        except OSError:
            continue
        for name in sorted(names):
            if name.startswith('.') or name in seen:
                continue
            pkg_dir = os.path.join(cellar, name)
            if not os.path.isdir(pkg_dir):
                continue
            bottle = bottle_from_keg(name, pkg_dir, prefix)
            if bottle:
                seen.add(name)
                result.append(bottle)
    return result

def cellar_fallback(brew, reason):
    print(reason)
    result = packages_from_cellar(brew)
    if result:
        print("Using Cellar receipts for %d packages" % len(result))
        return result
    return []

def _join_str_list(value):
    """Flatten brew conflicts_with / name lists (and rare dict forms) to a string."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ', '.join(str(v) for v in value if v is not None and v != '')
    if isinstance(value, dict):
        parts = []
        for item in value.values():
            if isinstance(item, list):
                parts.extend(str(v) for v in item if v is not None and v != '')
            elif item is not None and item != '':
                parts.append(str(item))
        return ', '.join(parts) if parts else None
    return str(value)

def bottle_from_cask(cask_json):
    """Map one brew info --json=v2 cask entry to a homebrew row."""
    cask = {}
    attach_brew_json(cask, str(cask_json))

    # Prefer token as stable name (listing key); tip used joined display names.
    if cask_json.get('token'):
        cask['name'] = cask_json['token']
    elif isinstance(cask_json.get('name'), list) and cask_json['name']:
        cask['name'] = str(cask_json['name'][0])
    elif cask_json.get('name'):
        cask['name'] = cask_json['name']

    if isinstance(cask_json.get('name'), list) and cask_json['name']:
        cask['full_name'] = ', '.join(str(n) for n in cask_json['name'] if n)
    elif cask_json.get('full_token'):
        cask['full_name'] = cask_json['full_token']

    conflicts = _join_str_list(cask_json.get('conflicts_with'))
    if conflicts:
        cask['conflicts_with'] = conflicts

    if cask_json.get('desc') is not None:
        cask['desc'] = cask_json['desc']
    if cask_json.get('homepage') is not None:
        cask['homepage'] = cask_json['homepage']
    if cask_json.get('caveats') is not None:
        cask['caveats'] = cask_json['caveats']
    if cask_json.get('deprecation_date') is not None:
        cask['deprecation_date'] = cask_json['deprecation_date']
    if cask_json.get('deprecation_reason') is not None:
        cask['deprecation_reason'] = cask_json['deprecation_reason']

    if 'outdated' in cask_json:
        cask['outdated'] = to_bool(cask_json['outdated'])
    if 'pinned' in cask_json:
        cask['pinned'] = to_bool(cask_json['pinned'])
    if 'deprecated' in cask_json:
        cask['deprecated'] = to_bool(cask_json['deprecated'])

    if 'installed' in cask_json and cask_json['installed'] is not None:
        cask['installed_version'] = cask_json['installed']
    if 'installed_time' in cask_json and cask_json['installed_time'] is not None:
        cask['install_time'] = str(cask_json['installed_time'])

    return cask

def bottle_from_formula(formula_json):
    """Map one brew formula entry (json=v1 item or json=v2 formulae[]) to a row."""
    brew = formula_json
    bottle = {}
    attach_brew_json(bottle, str(brew))

    if "full_name" in brew:
        bottle["full_name"] = brew["full_name"]
    if "name" in brew:
        bottle["name"] = brew["name"]

    if "oldnames" in brew and len(brew["oldnames"]) > 0:
        bottle["oldname"] = ', '.join(brew["oldnames"])
    if "aliases" in brew and len(brew["aliases"]) > 0:
        bottle["aliases"] = ', '.join(brew["aliases"])

    if "desc" in brew and brew["desc"] is not None:
        bottle["desc"] = brew["desc"]
    if "homepage" in brew and brew["homepage"] is not None:
        bottle["homepage"] = brew["homepage"]
    if "license" in brew and brew["license"] is not None:
        bottle["license"] = brew["license"]

    if "versions" in brew and brew["versions"] is not None:
        if "stable" in brew["versions"] and brew["versions"]["stable"] is not None:
            bottle["version"] = brew["versions"]["stable"]

    if "installed" in brew and len(brew["installed"]) > 0:
        installed = brew["installed"][0]
        if "version" in installed and installed["version"] is not None:
            bottle["installed_version"] = installed["version"]
        if "installed_versions" in installed and installed["installed_versions"] is not None:
            bottle["installed_versions"] = installed["installed_versions"]
        if "installed_as_dependency" in installed:
            bottle["installed_as_dependency"] = to_bool(installed["installed_as_dependency"])
        if "installed_on_request" in installed:
            bottle["installed_on_request"] = to_bool(installed["installed_on_request"])
        if "pinned" in installed:
            bottle["pinned"] = to_bool(installed["pinned"])
        if "outdated" in installed:
            bottle["outdated"] = to_bool(installed["outdated"])

    if "dependencies" in brew and brew["dependencies"] is not None:
        bottle["dependencies"] = ', '.join(brew["dependencies"])
    if "build_dependencies" in brew and brew["build_dependencies"] is not None:
        bottle["build_dependencies"] = ', '.join(brew["build_dependencies"])
    if "optional_dependencies" in brew and brew["optional_dependencies"] is not None:
        bottle["optional_dependencies"] = ', '.join(brew["optional_dependencies"])
    if "recommended_dependencies" in brew and brew["recommended_dependencies"] is not None:
        bottle["recommended_dependencies"] = ', '.join(brew["recommended_dependencies"])

    if "keg_only" in brew:
        bottle["keg_only"] = to_bool(brew["keg_only"])
    if "keg_only_reason" in brew and brew["keg_only_reason"] is not None:
        bottle["keg_only_reason"] = brew["keg_only_reason"]

    if "deprecated" in brew:
        bottle["deprecated"] = to_bool(brew["deprecated"])
    if "deprecation_date" in brew and brew["deprecation_date"] is not None:
        bottle["deprecation_date"] = brew["deprecation_date"]
    if "deprecation_reason" in brew and brew["deprecation_reason"] is not None:
        bottle["deprecation_reason"] = brew["deprecation_reason"]
    if "deprecation_replacement_formula" in brew and brew["deprecation_replacement_formula"] is not None:
        bottle["deprecation_replacement_formula"] = brew["deprecation_replacement_formula"]

    if "disabled" in brew:
        bottle["disabled"] = to_bool(brew["disabled"])
    if "disable_date" in brew and brew["disable_date"] is not None:
        bottle["disable_date"] = brew["disable_date"]
    if "disable_reason" in brew and brew["disable_reason"] is not None:
        bottle["disable_reason"] = brew["disable_reason"]
    if "disable_replacement_formula" in brew and brew["disable_replacement_formula"] is not None:
        bottle["disable_replacement_formula"] = brew["disable_replacement_formula"]

    if "linked_keg" in brew and brew["linked_keg"] is not None:
        bottle["linked_keg"] = brew["linked_keg"]

    if "pinned" in brew:
        bottle["pinned"] = to_bool(brew["pinned"])

    if "outdated" in brew:
        bottle["outdated"] = to_bool(brew["outdated"])

    if "newest_install" in brew:
        bottle["newest_install"] = to_bool(brew["newest_install"])

    if "built_as_bottle" in brew:
        bottle["built_as_bottle"] = to_bool(brew["built_as_bottle"])

    if "install_time" in brew and brew["install_time"] is not None:
        bottle["install_time"] = brew["install_time"]

    return bottle

def rows_from_homebrew_json(homebrew_json):
    """Accept json=v2 {formulae,casks} or legacy json=v1 formula list."""
    result = []
    if isinstance(homebrew_json, dict):
        for cask_json in homebrew_json.get('casks') or []:
            row = bottle_from_cask(cask_json)
            if row.get('name'):
                result.append(row)
        for formula_json in homebrew_json.get('formulae') or []:
            result.append(bottle_from_formula(formula_json))
        return result
    if isinstance(homebrew_json, list):
        for formula_json in homebrew_json:
            result.append(bottle_from_formula(formula_json))
        return result
    return result

def get_brew_info(brew):
    """Get detailed Homebrew package information"""
    # Get homebrew owner with error handling for missing UID
    try:
        homebrew_owner = pwd.getpwuid(os.stat(brew).st_uid).pw_name
        user_home = pwd.getpwnam(homebrew_owner).pw_dir
    except (KeyError, OSError):
        # If we can't determine the owner or user doesn't exist, fall back to filesystem inspection
        print("Homebrew owner lookup failed - trying filesystem inspection")
        cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
        return get_basic_brew_info_direct(brew, cachedir)
    
    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))

    # brew.sh runs xcrun if xcode-select has a path; skip brew when clang is absent
    if not developer_dir_has_clang():
        cellar_packages = cellar_fallback(
            brew, "Skipping brew info (no usable Xcode/CLT) - reading Cellar"
        )
        if cellar_packages:
            return cellar_packages
        return get_basic_brew_info_direct(brew, cachedir)

    # Create wrapper script to avoid root detection
    wrapper_script = f"{cachedir}/brew_wrapper.sh"
    with open(wrapper_script, 'w') as f:
        f.write(f"""#!/bin/bash
export HOME={user_home}
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin
export HOMEBREW_PREFIX={os.path.dirname(os.path.dirname(brew))}
export HOMEBREW_CELLAR=$HOMEBREW_PREFIX/Cellar
export HOMEBREW_REPOSITORY=$HOMEBREW_PREFIX
export HOMEBREW_SHELLENV_PREFIX=$HOMEBREW_PREFIX
exec {brew} "$@"
""")
    os.chmod(wrapper_script, 0o755)
    
    # json=v2 includes installed casks + formulae (tip); keep local wrapper/Cellar fallbacks
    wrapper_cmd = f"/usr/bin/sudo -u {homebrew_owner} {wrapper_script} info --json=v2 --installed > {cachedir}/homebrew.json 2>/dev/null"
    exit_code = os.system(wrapper_cmd)
    
    # If wrapper fails, try direct execution
    if exit_code != 0:
        direct_cmd = f"/usr/bin/sudo -u {homebrew_owner} {brew} info --json=v2 --installed > {cachedir}/homebrew.json 2>/dev/null"
        exit_code = os.system(direct_cmd)
    
    # If brew info JSON fails, read Cellar receipts (no Xcode/API needed)
    if exit_code != 0:
        try:
            os.remove(wrapper_script)
        except OSError:
            pass
        try:
            os.remove(cachedir+"/homebrew.json")
        except OSError:
            pass
        cellar_packages = cellar_fallback(brew, "brew info --json failed - reading Cellar")
        if cellar_packages:
            return cellar_packages
        print("Homebrew commands failed - trying filesystem inspection")
        return get_basic_brew_info_direct(brew, cachedir)

    # Load the homebrew json
    try:
        with open(cachedir+"/homebrew.json", 'r') as f:
            json_data = f.read().strip()
        if not json_data:
            cellar_packages = cellar_fallback(brew, "Homebrew JSON empty - reading Cellar")
            if cellar_packages:
                return cellar_packages
            return []
        homebrew_json = json.loads(json_data)
    except (json.JSONDecodeError, IOError) as e:
        cellar_packages = cellar_fallback(brew, "Homebrew JSON unreadable - reading Cellar")
        if cellar_packages:
            return cellar_packages
        return []

    result = rows_from_homebrew_json(homebrew_json)

    # Cleanup
    try:
        os.remove(cachedir+"/homebrew.json")
        os.remove(wrapper_script)
    except OSError:
        pass

    return result

def get_basic_brew_info(cachedir, brew=None):
    """Legacy list-file path; prefer Cellar receipts over name-only stubs."""
    if brew:
        cellar_packages = packages_from_cellar(brew)
        if cellar_packages:
            try:
                os.remove(cachedir+"/homebrew_basic.txt")
            except OSError:
                pass
            return cellar_packages

    result = []
    try:
        with open(cachedir+"/homebrew_basic.txt", 'r') as f:
            packages = f.read().strip().split('\n')
        result = create_basic_packages_data(packages, cachedir)
        try:
            os.remove(cachedir+"/homebrew_basic.txt")
        except OSError:
            pass
    except IOError as e:
        print(f"Error reading basic homebrew list: {e}")
        return []

    return result

def get_homebrew_prefix(brew, cachedir, homebrew_owner):
    """Dynamically determine Homebrew prefix using brew --prefix"""
    prefix = None
    
    # If homebrew_owner is None, skip user-based lookup and go straight to fallback
    if not homebrew_owner:
        # Fallback to common prefixes if brew --prefix fails
        if os.path.exists("/usr/local/Homebrew"):
            prefix = "/usr/local/Homebrew"
        elif os.path.exists("/opt/homebrew"):
            prefix = "/opt/homebrew"
        return prefix
    
    try:
        import pwd
        if not developer_dir_has_clang():
            raise Exception('skip brew --prefix')
        uid = pwd.getpwnam(homebrew_owner).pw_uid
        user_home = pwd.getpwnam(homebrew_owner).pw_dir

        # Determine common Homebrew bin paths
        homebrew_bin_paths = [
            "/opt/homebrew/bin", # Apple Silicon
            "/usr/local/bin"     # Intel
        ]
        if os.path.dirname(brew) not in homebrew_bin_paths:
            homebrew_bin_paths.insert(0, os.path.dirname(brew))
        
        # Construct a PATH that prioritizes user's Homebrew installation
        path_env = ":".join(homebrew_bin_paths + os.environ.get("PATH", "").split(':'))

        # Execute brew --prefix with proper environment
        prefix_cmd = [
            'launchctl', 'asuser', str(uid),
            'sudo', '-u', homebrew_owner,
            'env',
            f'HOME={user_home}',
            f'PATH={path_env}',
            brew, '--prefix'
        ]
        result = subprocess.run(prefix_cmd, capture_output=True, text=True, timeout=10)

        if result.returncode == 0 and result.stdout.strip():
            prefix = result.stdout.strip()
    except Exception as e:
        pass

    # Fallback to common prefixes if brew --prefix fails
    if not prefix:
        if os.path.exists("/usr/local/Homebrew"):
            prefix = "/usr/local/Homebrew"
        elif os.path.exists("/opt/homebrew"):
            prefix = "/opt/homebrew"
    
    return prefix

def get_basic_brew_info_direct(brew, cachedir):
    """Get basic package info directly when command execution fails"""
    cellar_packages = packages_from_cellar(brew)
    if cellar_packages:
        print("Using Cellar receipts for %d packages" % len(cellar_packages))
        return cellar_packages

    result = []
    import pwd
    
    # Get homebrew owner with error handling for missing UID
    try:
        homebrew_owner = pwd.getpwuid(os.stat(brew).st_uid).pw_name
        user_home = pwd.getpwnam(homebrew_owner).pw_dir
    except (KeyError, OSError):
        # If we can't determine the owner or user doesn't exist, skip command execution
        homebrew_owner = None
        user_home = None
    
    wrapper_script = None
    exit_code = 1  # Default to failure if we can't determine owner
    
    # Never invoke brew if it would make macOS offer to install CLT
    if homebrew_owner and user_home and developer_dir_has_clang():
        try:
            import pwd
            uid = pwd.getpwnam(homebrew_owner).pw_uid
            launchctl_cmd = f"launchctl asuser {uid} sudo -u {homebrew_owner} {brew} list --formula > {cachedir}/homebrew_simple.txt 2>&1"
            exit_code = os.system(launchctl_cmd)
        except Exception as e:
            exit_code = 1
        
        # If that fails, try with login shell
        if exit_code != 0:
            login_cmd = f"/usr/bin/sudo -i -u {homebrew_owner} {brew} list --formula > {cachedir}/homebrew_simple.txt 2>&1"
            exit_code = os.system(login_cmd)
        
        # If that fails, create and try the wrapper script
        if exit_code != 0:
            wrapper_script = f"{cachedir}/brew_simple.sh"
            with open(wrapper_script, 'w') as f:
                f.write(f"""#!/bin/bash
export HOME={user_home}
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin
export HOMEBREW_PREFIX={os.path.dirname(os.path.dirname(brew))}
export HOMEBREW_CELLAR=$HOMEBREW_PREFIX/Cellar
export HOMEBREW_REPOSITORY=$HOMEBREW_PREFIX
export HOMEBREW_SHELLENV_PREFIX=$HOMEBREW_PREFIX
export HOMEBREW_CACHE=$HOMEBREW_PREFIX/var/cache
export HOMEBREW_LOGS=$HOMEBREW_PREFIX/var/log
export HOMEBREW_TEMP=$HOMEBREW_PREFIX/var/tmp

# Try to source the user's shell environment
if [ -f "$HOME/.zshrc" ]; then
    source "$HOME/.zshrc" 2>/dev/null
elif [ -f "$HOME/.bash_profile" ]; then
    source "$HOME/.bash_profile" 2>/dev/null
elif [ -f "$HOME/.bashrc" ]; then
    source "$HOME/.bashrc" 2>/dev/null
fi

# Use --formula to avoid version detection issues
{brew} list --formula 2>/dev/null || echo "No packages found"
""")
            os.chmod(wrapper_script, 0o755)
            
            cmd = f"/usr/bin/sudo -u {homebrew_owner} {wrapper_script} > {cachedir}/homebrew_simple.txt 2>&1"
            exit_code = os.system(cmd)

    # Check what we got
    brew_list_output = ""
    try:
        with open(f"{cachedir}/homebrew_simple.txt", 'r') as f:
            brew_list_output = f.read().strip()
    except IOError:
        pass

    packages_found_via_brew = False
    if exit_code == 0 and brew_list_output and brew_list_output != "No packages found":
        packages = [pkg.strip() for pkg in brew_list_output.split('\n') if pkg.strip()]
        if packages:
            packages_found_via_brew = True
            return create_basic_packages_data(packages, cachedir)

    if not packages_found_via_brew:
        # Filesystem inspection as a last resort
        homebrew_prefix = get_homebrew_prefix(brew, cachedir, homebrew_owner)

        if homebrew_prefix:
            cellar_paths = [
                os.path.join(homebrew_prefix, "Cellar"),
                os.path.join(os.path.dirname(homebrew_prefix), "Cellar")
            ]
            
            found_cellar = False
            for cellar_path in cellar_paths:
                if os.path.isdir(cellar_path):
                    fs_packages = []
                    for pkg_dir in os.listdir(cellar_path):
                        full_pkg_path = os.path.join(cellar_path, pkg_dir)
                        if os.path.isdir(full_pkg_path) and not pkg_dir.startswith('.'):
                            fs_packages.append(pkg_dir)
                    if fs_packages:
                        return create_basic_packages_data(fs_packages, cachedir)
                    found_cellar = True
                    break

    # Cleanup
    try:
        os.remove(f"{cachedir}/homebrew_simple.txt")
        if wrapper_script and os.path.exists(wrapper_script):
            os.remove(wrapper_script)
    except OSError:
        pass
    
    return result

def to_bool(s):
    if s == "":
        return ""
    elif s == True or s == "YES" or s == "Yes" or s == "yes" or s == "1":
        return 1
    else:
        return 0

def main():
    """Main"""

    # Remove old homebrew.sh script, if it exists
    if os.path.isfile(os.path.dirname(os.path.realpath(__file__))+'/homebrew.sh'):
        os.remove(os.path.dirname(os.path.realpath(__file__))+'/homebrew.sh')
    
    # Check if homebrew exists and determine the correct path
    brew = None

    # Prioritize Apple Silicon Homebrew path
    if os.path.isfile("/opt/homebrew/bin/brew"):
        brew = "/opt/homebrew/bin/brew"
    # Fallback to Intel Homebrew path
    elif os.path.isfile("/usr/local/bin/brew"):
        brew = "/usr/local/bin/brew"
    else:
        # As a last resort, try to find brew in PATH
        import shutil
        brew = shutil.which("brew")
        if not brew:
            # Create empty plist if Homebrew is not installed
            cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
            if not os.path.exists(cachedir):
                os.makedirs(cachedir)
            output_plist = os.path.join(cachedir, 'homebrew.plist')
            try:
                with open(output_plist, 'wb') as f:
                    plistlib.dump([], f)
            except Exception:
                pass
            return

    # Ensure brew is an absolute path
    if not os.path.isabs(brew):
        brew = os.path.abspath(brew)

    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
    # Create cache dir if it does not exist
    if not os.path.exists(cachedir):
        os.makedirs(cachedir)

    result = []

    # Try normal Homebrew detection first
    result = get_brew_info(brew)
    
    # If normal detection fails or returns empty results, try basic detection
    if not result:
        try:
            import platform
            macos_version = platform.mac_ver()[0]
            major_version = int(macos_version.split('.')[0])
            
            # For very new macOS versions that might not be fully supported yet
            # Use fallback only for versions that are truly problematic
            if major_version >= 99:  # Disabled - no known problematic versions
                print("macOS version not fully supported by Homebrew - using basic package detection")
                result = get_basic_brew_info_direct(brew, os.path.dirname(os.path.realpath(__file__)) + '/cache')
        except:
            # If version check fails, try basic detection anyway
            result = get_basic_brew_info_direct(brew, os.path.dirname(os.path.realpath(__file__)) + '/cache')

    # Write homebrew results to cache
    output_plist = os.path.join(cachedir, 'homebrew.plist')
    try:
        with open(output_plist, 'wb') as f:
            plistlib.dump(result, f)
    except Exception:
        # Fallback to JSON if plist fails
        output_json = os.path.join(cachedir, 'homebrew.json')
        with open(output_json, 'w') as f:
            json.dump(result, f)
        print("Error saving Homebrew data - using JSON fallback")

if __name__ == '__main__':
    main()
