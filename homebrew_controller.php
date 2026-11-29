<?php 

/**
 * homebrew module class
 *
 * @package munkireport
 * @author tuxudo
 **/
class Homebrew_controller extends Module_controller
{
    /*** Protect methods with auth! ****/
    function __construct()
    {
        // Store module path
        $this->module_path = dirname(__FILE__);
    }

    /**
     * Default method
     * @author tuxudo
     *
     **/
    function index()
    {
        echo "You've loaded the homebrew module!";
    }

    /**
     * Button widget API: return label/count pairs for boolean fields
     *
     * @param string $column Column name
     * @return void
     * @author tuxudo
     **/
    public function get_button_widget($column = '')
    {
        // Sanitize input
        $column = preg_replace("/[^A-Za-z0-9_\-]+/", '', $column);
        
        // Whitelist allowed boolean columns to prevent column injection
        $allowed_columns = [
            'outdated', 'deprecated'
        ];
        
        if (!in_array($column, $allowed_columns)) {
            jsonView([]);
            return;
        }

        if (!$this->authorized()) {
            jsonError('Not authorized', 403);
            return;
        }

        // Safe to use column name since it's whitelisted
        // Count packages, not devices - each row in homebrew table is a package
        $sql = "SELECT COUNT(CASE WHEN `$column` = 1 THEN 1 END) AS 'yes',
                    COUNT(CASE WHEN `$column` = 0 THEN 1 END) AS 'no',
                    COUNT(CASE WHEN `$column` IS NULL THEN 1 END) AS 'unknown'
                    FROM homebrew
                    LEFT JOIN reportdata USING (serial_number)
                    WHERE ".get_machine_group_filter('');

        $out = [];
        $queryobj = new Homebrew_model();
        $result = $queryobj->query($sql);
        if ($result && isset($result[0])) {
            foreach($result[0] as $label => $value){
                $out[] = ['label' => $label, 'count' => $value];
            }
        }

        jsonView($out);
    }

    /**
     * Get outdated packages statistics
     *
     * @return void
     * @author tuxudo
     **/
    public function get_outdated()
    {
        if (!$this->authorized()) {
            jsonError('Not authorized', 403);
            return;
        }

        // Count packages, not devices - each row in homebrew table is a package
        $sql = "SELECT COUNT(CASE WHEN `outdated` = 1 THEN 1 END) AS 'yes',
                    COUNT(CASE WHEN `outdated` = 0 THEN 1 END) AS 'no',
                    COUNT(CASE WHEN `outdated` IS NULL THEN 1 END) AS 'unknown'
                    FROM homebrew
                    LEFT JOIN reportdata USING (serial_number)
                    WHERE ".get_machine_group_filter('');

        $out = [];
        $queryobj = new Homebrew_model();
        $result = $queryobj->query($sql);
        if ($result && isset($result[0])) {
            foreach($result[0] as $label => $value){
                $out[] = ['label' => $label, 'count' => $value];
            }
        }

        jsonView($out);
    }

    /**
     * Get deprecated packages statistics
     *
     * @return void
     * @author tuxudo
     **/
    public function get_deprecated()
    {
        if (!$this->authorized()) {
            jsonError('Not authorized', 403);
            return;
        }

        // Count packages, not devices - each row in homebrew table is a package
        $sql = "SELECT COUNT(CASE WHEN `deprecated` = 1 THEN 1 END) AS 'yes',
                    COUNT(CASE WHEN `deprecated` = 0 THEN 1 END) AS 'no',
                    COUNT(CASE WHEN `deprecated` IS NULL THEN 1 END) AS 'unknown'
                    FROM homebrew
                    LEFT JOIN reportdata USING (serial_number)
                    WHERE ".get_machine_group_filter('');

        $out = [];
        $queryobj = new Homebrew_model();
        $result = $queryobj->query($sql);
        if ($result && isset($result[0])) {
            foreach($result[0] as $label => $value){
                $out[] = ['label' => $label, 'count' => $value];
            }
        }

        jsonView($out);
    }

    /**
     * Retrieve data in json format
     *
     **/
    public function get_data($serial_number = '')
    {
        // Remove non-serial number characters
        $serial_number = preg_replace("/[^A-Za-z0-9_\-]/", '', $serial_number);

        $obj = new View();

        if (! $this->authorized()) {
            $obj->view('json', array('msg' => 'Not authorized'));
            return;
        }

        $sql = "SELECT name, full_name, oldname, aliases, `desc`, homepage, install_time, installed_version, installed_versions, versions_stable, linked_keg, dependencies, build_dependencies, recommended_dependencies, runtime_dependencies, optional_dependencies, requirements, options, used_options, caveats, conflicts_with, built_as_bottle, installed_as_dependency, installed_on_request, poured_from_bottle, versions_bottle, keg_only, outdated, deprecated, deprecation_date, deprecation_reason, pinned, versions_devel, versions_head
                        FROM homebrew
                        WHERE serial_number = ?";

        $queryobj = new Homebrew_model();
        $homebrew_tab = $queryobj->query($sql, [$serial_number]);
        $obj->view('json', array('msg' => current(array('msg' => $homebrew_tab)))); 
    }
    
    /**
     * Get list data for scroll widget
     *
     * @param string $column Column name
     * @return void
     * @author tuxudo
     **/
    public function get_list($column = '')
    {
        // Sanitize input
        $column = preg_replace("/[^A-Za-z0-9_\-]+/", '', $column);
        
        // Whitelist allowed columns to prevent column injection
        $allowed_columns = [
            'name', 'full_name', 'oldname', 'aliases', 'desc', 'homepage', 
            'installed_version', 'versions_stable', 'linked_keg', 'dependencies',
            'build_dependencies', 'recommended_dependencies', 'runtime_dependencies',
            'optional_dependencies', 'requirements', 'options', 'used_options',
            'caveats', 'conflicts_with', 'deprecation_date', 'deprecation_reason'
        ];
        
        if (empty($column) || !in_array($column, $allowed_columns)) {
            jsonView([]);
            return;
        }

        if (!$this->authorized()) {
            jsonError('Not authorized', 403);
            return;
        }

        // Use the same pattern as backblaze/superman modules
        $sql = "SELECT `$column` AS label, COUNT(*) AS count 
                FROM homebrew
                LEFT JOIN reportdata USING (serial_number)
                ".get_machine_group_filter()."
                AND `$column` <> '' AND `$column` IS NOT NULL 
                GROUP BY `$column`
                ORDER BY count DESC";

        $queryobj = new Homebrew_model();
        jsonView($queryobj->query($sql));
    }
} // END class Homebrew_controller
