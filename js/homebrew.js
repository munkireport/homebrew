// Homebrew JavaScript module loaded

// Filter functions for search components

/**
 * Outdated packages filter
 * Column index 6: homebrew.outdated
 */
var outdated_filter = function(colNumber, d) {
    if(d.search.value.match(/^outdated_yes$/))
    {
        d.columns[colNumber].search.value = '= 1';
        d.search.value = '';
    }
    if(d.search.value.match(/^outdated_no$/))
    {
        d.columns[colNumber].search.value = '= 0';
        d.search.value = '';
    }
    if(d.search.value.match(/^outdated_unknown$/))
    {
        d.columns[colNumber].search.value = 'IS NULL';
        d.search.value = '';
    }
}

/**
 * Deprecated packages filter
 * Column index 12: homebrew.deprecated
 */
var deprecated_filter = function(colNumber, d) {
    if(d.search.value.match(/^deprecated_yes$/))
    {
        d.columns[colNumber].search.value = '= 1';
        d.search.value = '';
    }
    if(d.search.value.match(/^deprecated_no$/))
    {
        d.columns[colNumber].search.value = '= 0';
        d.search.value = '';
    }
    if(d.search.value.match(/^deprecated_unknown$/))
    {
        d.columns[colNumber].search.value = 'IS NULL';
        d.search.value = '';
    }
}

// Formatter functions for boolean columns

/**
 * Format outdated packages - Yes = warning (yellow), No = success (green)
 */
var formatHomebrewOutdated = function(colNumber, row) {
    var col = $('td:eq(' + colNumber + ')', row),
        colvar = col.text().trim();
    
    if (colvar === '1') {
        col.html('<span class="label label-warning">' + i18n.t('yes') + '</span>');
    } else if (colvar === '0') {
        col.html('<span class="label label-success">' + i18n.t('no') + '</span>');
    } else {
        col.html('<span class="label label-default">' + i18n.t('unknown') + '</span>');
    }
}

/**
 * Format deprecated packages - Yes = danger (red), No = success (green)
 */
var formatHomebrewDeprecated = function(colNumber, row) {
    var col = $('td:eq(' + colNumber + ')', row),
        colvar = col.text().trim();
    
    if (colvar === '1') {
        col.html('<span class="label label-danger">' + i18n.t('yes') + '</span>');
    } else if (colvar === '0') {
        col.html('<span class="label label-success">' + i18n.t('no') + '</span>');
    } else {
        col.html('<span class="label label-default">' + i18n.t('unknown') + '</span>');
    }
}

/**
 * Format boolean fields as plain Yes/No text without colors
 */
var formatHomebrewPlain = function(colNumber, row) {
    var col = $('td:eq(' + colNumber + ')', row),
        colvar = col.text().trim();
    
    if (colvar === '1') {
        col.html(i18n.t('yes'));
    } else if (colvar === '0') {
        col.html(i18n.t('no'));
    } else {
        col.html(i18n.t('unknown'));
    }
}

// Make filter functions globally accessible
window.outdated_filter = outdated_filter;
window.deprecated_filter = deprecated_filter;

// Make formatter functions globally accessible
window.formatHomebrewOutdated = formatHomebrewOutdated;
window.formatHomebrewDeprecated = formatHomebrewDeprecated;
window.formatHomebrewPlain = formatHomebrewPlain;
