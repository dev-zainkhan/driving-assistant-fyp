param($src, $dst, $gif)
# Slide 2 test idea: news 1 -> "Cannot see well" -> our animation -> news 2 (what really happened) -> one closing line.
function RGB($r, $g, $b) { $r + 256 * $g + 65536 * $b }
$pp = New-Object -ComObject PowerPoint.Application
$p = $pp.Presentations.Open($src, 0, 0, 0)
$s = $p.Slides(2)
$n1 = $s.Shapes("Anim 1 zoom 2"); $c1 = $s.Shapes("Anim 1 zoom 3"); $n2 = $s.Shapes("Anim 4 zoom 8"); $c2 = $s.Shapes("Anim 4 zoom 9")
$red = RGB 226 75 74; $orange = RGB 239 159 39

# our animation (top right), centred over news 2
$cw = 280; $ch = $cw * 216 / 520; $cx = $n2.Left + $n2.Width / 2 - $cw / 2; $cy = 46
$clip = $s.Shapes.AddPicture($gif, 0, -1, $cx, $cy, $cw, $ch); $clip.Name = "Our animation"; $clip.AlternativeText = "Our animation: the driver does not see the motorcycle"
$clip.Line.Visible = -1; $clip.Line.ForeColor.RGB = $orange; $clip.Line.Weight = 2

function Arrow($x1, $y1, $x2, $y2, $name) {
  $l = $s.Shapes.AddLine($x1, $y1, $x2, $y2); $l.Name = $name
  $l.Line.ForeColor.RGB = $red; $l.Line.Weight = 3.5; $l.Line.EndArrowheadStyle = 2; $l.Line.EndArrowheadLength = 2; $l.Line.EndArrowheadWidth = 2
  return $l
}
function Label($text, $x, $y, $w, $size, $rgb, $name) {
  $t = $s.Shapes.AddTextbox(1, $x, $y, $w, 30); $t.Name = $name
  $r = $t.TextFrame.TextRange; $r.Text = $text; $r.Font.Name = "Calibri"; $r.Font.Size = $size; $r.Font.Bold = -1; $r.Font.Color.RGB = $rgb
  $t.TextFrame.MarginLeft = 0; $t.TextFrame.MarginRight = 0; $t.TextFrame.WordWrap = -1; $r.ParagraphFormat.Alignment = 2
  return $t
}
$ay = $cy + $ch / 2
$a1 = Arrow ($n1.Left + $n1.Width + 8) $ay ($cx - 8) $ay "Arrow 1"
$l1 = Label "Cannot see well" ($n1.Left + $n1.Width + 8) ($ay - 30) ($cx - $n1.Left - $n1.Width - 16) 16 (RGB 247 193 193) "Label 1"
$a2 = Arrow ($cx + $cw / 2) ($cy + $ch + 5) ($cx + $cw / 2) ($n2.Top - 5) "Arrow 2"

# closing line, bottom left
$m = $s.Shapes.AddTextbox(1, $n1.Left, 372, 520, 90); $m.Name = "Closing line"
$r = $m.TextFrame.TextRange; $r.Text = "The danger was there.`rThe driver did not see it in time."; $r.Font.Name = "Calibri"; $r.Font.Size = 28; $r.Font.Bold = -1; $r.Font.Color.RGB = (RGB 255 255 255)
$r.Paragraphs(2).Font.Color.RGB = $orange; $m.TextFrame.MarginLeft = 0

# animation order: news 1, arrow, label, our animation, arrow, news 2, closing line
$seq = $s.TimeLine.MainSequence; while ($seq.Count -gt 0) { $seq.Item(1).Delete() }
function Fx($shape, $effect, $trigger, $dir) {
  $e = $seq.AddEffect($shape, $effect, 0, $trigger); $e.Timing.Duration = 0.6
  if ($dir) { $e.EffectParameters.Direction = $dir }
  return $e
}
$e = Fx $n1 23 3; $e.Timing.TriggerDelayTime = 0.3; Fx $c1 10 2 | Out-Null
$e = Fx $a1 22 3 4; $e.Timing.TriggerDelayTime = 0.4
Fx $l1 10 2 | Out-Null
$e = Fx $clip 23 3; $e.Timing.TriggerDelayTime = 0.2
$e = Fx $a2 22 3 1; $e.Timing.TriggerDelayTime = 3.5
$e = Fx $n2 23 3; $e.Timing.TriggerDelayTime = 0.2; Fx $c2 10 2 | Out-Null
$e = Fx $m 10 3; $e.Timing.TriggerDelayTime = 0.8
$p.SaveAs($dst); "effects $($seq.Count)"; $p.Close()
