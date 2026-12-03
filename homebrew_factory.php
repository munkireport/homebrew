<?php

/** @var \Illuminate\Database\Eloquent\Factory $factory */
$factory->define(Homebrew_model::class, function (Faker\Generator $faker, array $attributes = []) {
    static $pools = [];

    $pkgs = [
        ['git', 'Git', 'Distributed version control system', 'https://git-scm.com', 'openssl@3,pcre2'],
        ['wget', 'Wget', 'Internet file retriever', 'https://www.gnu.org/software/wget/', 'libidn2,openssl@3'],
        ['python@3.12', 'Python', 'Interpreted, interactive, object-oriented programming language', 'https://www.python.org/', 'mpdecimal,openssl@3,sqlite'],
        ['node', 'Node.js', 'Platform built on V8 to build network applications', 'https://nodejs.org/', 'brotli,icu4c,libnghttp2,libuv,openssl@3'],
        ['jq', 'jq', 'Lightweight and flexible command-line JSON processor', 'https://jqlang.github.io/jq/', 'oniguruma'],
        ['ffmpeg', 'FFmpeg', 'Play, record, convert, and stream audio and video', 'https://ffmpeg.org/', 'dav1d,lame,libvpx,opus,sdl2,x264'],
    ];

    $serial = $attributes['serial_number'] ?? '_default';
    if (! isset($pools[$serial]) || $pools[$serial] === []) {
        $pools[$serial] = $pkgs;
        shuffle($pools[$serial]);
    }
    list($name, $label, $desc, $home, $deps) = array_shift($pools[$serial]);
    $version = $faker->numerify('#.#.#');
    $outdated = $faker->boolean(25);

    return [
        'name' => $name,
        'full_name' => $name,
        'oldname' => '',
        'aliases' => '',
        'desc' => $desc,
        'homepage' => $home,
        'installed_versions' => $version,
        'versions_stable' => $outdated ? $faker->numerify('#.#.#') : $version,
        'linked_keg' => $version,
        'dependencies' => $deps,
        'build_dependencies' => 'pkg-config',
        'recommended_dependencies' => '',
        'runtime_dependencies' => $deps,
        'optional_dependencies' => '',
        'requirements' => 'macOS >= 12',
        'options' => '',
        'used_options' => '',
        'caveats' => '',
        'conflicts_with' => '',
        'built_as_bottle' => 'True',
        'installed_as_dependency' => $faker->boolean(30) ? 'True' : 'False',
        'installed_on_request' => $faker->boolean(70) ? 'True' : 'False',
        'poured_from_bottle' => 'True',
        'versions_bottle' => $version,
        'keg_only' => (strpos($name, '@') !== false) ? 'True' : 'False',
        'outdated' => $outdated ? 'True' : 'False',
        'pinned' => 'False',
        'versions_devel' => '',
        'versions_head' => '',
        'brew_json' => json_encode(['name' => $name, 'version' => $version]),
        'deprecated' => 'False',
        'deprecation_date' => null,
        'deprecation_reason' => null,
        'install_time' => $faker->dateTimeBetween('-1 year')->format('U'),
        'installed_version' => $version,
    ];
});
