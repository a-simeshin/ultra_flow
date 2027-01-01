$ErrorActionPreference = 'Stop'
$findings = foreach ($file in $args) {
    Invoke-ScriptAnalyzer -Path $file
}
if ($findings) {
    $findings | Format-List ScriptName, Line, RuleName, Message
    exit 1
}
