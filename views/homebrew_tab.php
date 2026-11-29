<div id="homebrew-tab"></div>
<?php
$enabled_modules = conf('modules', array());
if (in_array('homebrew_info', $enabled_modules)):
?>
<div id="homebrew_info_btn" style="font-size: large; float: right; margin-right: 10px;">
    <a href="<?php echo url('clients/detail/'.$serial_number); ?>#tab_homebrew_info-tab" title="Homebrew Info">
        <i class="btn btn-default tab-btn fa fa-info-circle"></i>
    </a>
</div>
<?php endif; ?>
<h2 data-i18n="homebrew.clienttab"></h2>
<div id="homebrew-msg" data-i18n="listing.loading" class="col-lg-12 text-center"></div>

<script>
$(document).on('appReady', function(){
    var esc = function(s) {
        return $('<div>').text(s == null ? '' : String(s)).html();
    };

    $.getJSON(appUrl + '/module/homebrew/get_data/' + serialNumber, function(data){

         // Check if we have data
        if (data.length == 0){
            $('#homebrew-msg').text(i18n.t('no_data'));
        } else {
            // Set count of homebrew items
            $('#homebrew-cnt').text(data.length);
            
            // Hide loading message
            $('#homebrew-msg').text('');

            // var skipThese = ['id','name','serial_number'];
            $.each(data, function(i,d){

                // Generate rows from data
                var rows = ''
                for (var prop in d){
                    if ((d[prop] == '' || d[prop] == null) && d[prop] !== 0){
                       // Do nothing for a blank entry
                       rows = rows
                    } 
                    else if(prop == 'outdated' && d[prop] == 1){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><span class="label label-warning">'+i18n.t('yes')+'</span></td></tr>';
                    }
                    else if(prop == 'outdated' && d[prop] == 0){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><span class="label label-success">'+i18n.t('no')+'</span></td></tr>';
                    }
                    else if(prop == 'deprecated' && d[prop] == 1){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><span class="label label-danger">'+i18n.t('yes')+'</span></td></tr>';
                    }
                    else if(prop == 'deprecated' && d[prop] == 0){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><span class="label label-success">'+i18n.t('no')+'</span></td></tr>';
                    }
                    else if((prop == 'built_as_bottle' || prop == 'installed_as_dependency' || prop == 'installed_on_request' || prop == 'poured_from_bottle' || prop == 'versions_bottle' || prop == 'keg_only' || prop == 'pinned' || prop == 'versions_devel' || prop == 'versions_head') && d[prop] == 1){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td>'+i18n.t('yes')+'</td></tr>';
                    }
                    else if((prop == 'built_as_bottle' || prop == 'installed_as_dependency' || prop == 'installed_on_request' || prop == 'poured_from_bottle' || prop == 'versions_bottle' || prop == 'keg_only' || prop == 'pinned' || prop == 'versions_devel' || prop == 'versions_head') && d[prop] == 0){
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td>'+i18n.t('no')+'</td></tr>';
                    }

                    else if(prop == 'homepage'){
                       var homepage = String(d[prop] || '');
                       if (/^https?:\/\//i.test(homepage)) {
                           rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><a href="'+esc(homepage)+'" rel="noopener noreferrer" target="_blank">'+esc(homepage)+'</a></td></tr>';
                       } else {
                           rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td>'+esc(homepage)+'</td></tr>';
                       }
                    }
                    else if(prop == 'install_time'){
                       var date = new Date(d[prop] * 1000);
                       rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td><span title="'+esc(moment(date).fromNow())+'">'+esc(moment(date).format('llll'))+'</span></td></tr>';
                    }
                    else if(prop == 'name'){
                       // Skip the 'name' because we use it elsewhere
                       rows = rows
                    }
                    else {
                        rows = rows + '<tr><th>'+i18n.t('homebrew.'+prop)+'</th><td>'+esc(d[prop])+'</td></tr>';
                    }
                }
                $('#homebrew-tab')
                    .append($('<h4>')
                        .append($('<i>')
                            .addClass('fa fa-beer'))
                        .append(document.createTextNode(' ' + (d.name || ''))))
                    .append($('<div style="max-width:1200px;">')
                        .addClass('table-responsive')
                        .append($('<table>')
                            .addClass('table table-striped table-condensed')
                            .append($('<tbody>')
                                .append(rows))))
            })
        }
    });
});
</script>
