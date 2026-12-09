param($src, $dst)
# Adds PowerPoint animations (from objectName "anim:<group>:<effect>"), smooth slide transitions, and hides the Sources slide.
$FX = @{ fade = 10; zoom = 23; wipe = 22; fly = 2 }
$pp = New-Object -ComObject PowerPoint.Application; $had = $pp.Presentations.Count
$p = $pp.Presentations.Open($src, 0, 0, 0)
foreach ($s in $p.Slides) {
  $s.SlideShowTransition.EntryEffect = 3849; $s.SlideShowTransition.Duration = 0.7
  if ($s.Shapes.HasTitle -and $s.Shapes.Title.TextFrame.TextRange.Text -eq "Sources") { $s.SlideShowTransition.Hidden = -1 }
  $list = @(); foreach ($sh in $s.Shapes) { if ($sh.Name -match '^anim:(\d+):(\w+)$') { $list += [pscustomobject]@{ sh = $sh; g = [int]$matches[1]; e = $matches[2]; z = $sh.ZOrderPosition } } }
  $seq = $s.TimeLine.MainSequence; $last = -1
  if ($s.SlideIndex -eq 1) { foreach ($sh in @($s.Shapes)) { if ($sh.Type -eq 14) { $ef = $seq.AddEffect($sh, 10, 0, 3); $ef.Timing.Duration = 0.6 } } }
  foreach ($o in ($list | Sort-Object g, z)) {
    $first = $o.g -ne $last; $trig = if ($first) { 3 } else { 2 }
    $ef = $seq.AddEffect($o.sh, $FX[$o.e], 0, $trig); $ef.Timing.Duration = 0.55; if ($first) { $ef.Timing.TriggerDelayTime = 0.25 }
    $last = $o.g; $o.sh.Name = "Anim $($o.g) $($o.e) $($o.z)"
  }
}
$p.SaveAs($dst); "slides $($p.Slides.Count)"; $p.Close(); if ($had -eq 0) { $pp.Quit() }
