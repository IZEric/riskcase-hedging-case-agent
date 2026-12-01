param([string]$code,[string]$orgid,[string]$tag)
$ErrorActionPreference='Continue'
$all=@()
$page=1
while($true){
  $body = "pageNum=$page&pageSize=100&column=szse&tabName=fulltext&plate=&stock=$code,$orgid&searchkey=&secdate=2023-01-01~2026-12-31&tDate=&type=&isHLtitle=true"
  $raw = curl.exe -s -m 45 -X POST "http://www.cninfo.com.cn/new/hisAnnouncement/query" -H "User-Agent: Mozilla/5.0" -H "Referer: http://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice" -H "Content-Type: application/x-www-form-urlencoded; charset=UTF-8" --data $body
  $raw=($raw -join '')
  if(-not $raw -or $raw.Trim().Length -lt 10){ break }
  try{$j=$raw|ConvertFrom-Json}catch{ break }
  if(-not $j.announcements){ break }
  foreach($a in $j.announcements){
    $d=[DateTimeOffset]::FromUnixTimeMilliseconds($a.announcementTime).ToString("yyyy-MM-dd")
    $t=$a.announcementTitle -replace '<em>','' -replace '</em>',''
    $all+=[pscustomobject]@{date=$d;title=$t;url=("http://static.cninfo.com.cn/"+$a.adjunctUrl)}
  }
  if($page -ge $j.totalpages){break}
  $page++
  Start-Sleep -Milliseconds 250
}
$hit = $all | Where-Object { $_.title -match '套期|套保|期货|衍生品|衍生工具' }
"==== $tag ($code) total=$($all.Count) hits=$($hit.Count)"
$hit | Sort-Object date | ForEach-Object { "$($_.date) | $($_.title) | $($_.url)" }
$all | ConvertTo-Json -Depth 3 | Out-File -Encoding utf8 ("_ann_$code.json")
