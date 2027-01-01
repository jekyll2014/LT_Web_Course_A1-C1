# Publishes site/ on the web server.
#   powershell -File deploy\deploy.ps1                          only the checks: is site/ complete, committed and up to date
#   powershell -File deploy\deploy.ps1 -Server user@host        checks, then copies site/ over ssh and compares version.txt
# The server keeps the version before this one in <Path>.old. The ssh user needs write access to the folder that holds Path.
param([string]$Server = '', [string]$Path = '/var/www/ltcourse', [string]$Address = 'https://lt_course.jekyll2026.duckdns.org')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
function Stop-Deploy($why) { Write-Host "Not published: $why"; exit 1 }
if ($Path -notmatch '^/[\w.-]+(/[\w.-]+)+$') { Stop-Deploy "the folder on the server must be a full path, at least two levels deep: $Path" }

if (git -C $root status --porcelain --untracked-files=no) { Stop-Deploy 'there are changes that are not committed (git status)' }
python -X utf8 "$root\tools\check_all.py"
if ($LASTEXITCODE -ne 0) { Stop-Deploy 'check_all.py found something' }
python -X utf8 "$root\tools\build_site.py"
if ($LASTEXITCODE -ne 0) { Stop-Deploy 'the site could not be built' }
if (git -C $root status --porcelain -- site) { Stop-Deploy 'site/ was older than its sources. It is built now: commit it and start again' }
$version = (Get-Content "$root\site\version.txt" -Raw).Trim()
Write-Host "Ready: version $version"
if (-not $Server) { exit 0 }

$pack = Join-Path $env:TEMP 'ltcourse-site.tgz'
tar -czf $pack -C "$root\site" .
if ($LASTEXITCODE -ne 0) { Stop-Deploy 'the files could not be packed' }
scp $pack "${Server}:/tmp/ltcourse-site.tgz"
if ($LASTEXITCODE -ne 0) { Stop-Deploy 'the copy to the server failed' }
Remove-Item $pack
# unpack beside the site, keep the present version, then replace the contents (the folder itself stays: it may be mounted)
$remote = @('set -e', "rm -rf $Path.new", "mkdir -p $Path $Path.new", "tar -xzf /tmp/ltcourse-site.tgz -C $Path.new", "test -s $Path.new/version.txt",
    "rm -rf $Path.old", "cp -a $Path $Path.old", "find $Path -mindepth 1 -delete", "cp -a $Path.new/. $Path/", "rm -rf $Path.new /tmp/ltcourse-site.tgz") -join '; '
ssh $Server $remote
if ($LASTEXITCODE -ne 0) { Stop-Deploy "the server reported an error; the version before is in $Path.old" }
$live = (Invoke-WebRequest "$Address/version.txt" -UseBasicParsing).Content.Trim()
if ($live -ne $version) { Stop-Deploy "the site answers with version '$live', not '$version'" }
Write-Host "Published: $Address, version $version"
