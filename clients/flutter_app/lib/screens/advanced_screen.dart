// Settings > Advanced (for the team): every fine-tuning number, grouped, with its range.
import 'package:flutter/material.dart';

import '../client.dart';
import '../protocol.dart';
import '../widgets/common.dart';

/// Keep a typed number inside the allowed range and on the step grid.
num clampToStep(num value, num min, num max, num step) {
  final v = value.clamp(min, max);
  final snapped = ((v - min) / step).round() * step + min;
  return (snapped * 1000).round() / 1000;
}

/// Advanced settings: the team's fine-tuning numbers by group.
class AdvancedScreen extends StatefulWidget {
  const AdvancedScreen({super.key, required this.client});
  final DaClient client;

  @override
  State<AdvancedScreen> createState() => _AdvancedScreenState();
}

/// Loads the numbers from GET /api/settings/advanced.
class _AdvancedScreenState extends State<AdvancedScreen> {
  List<Map<String, dynamic>>? _rows;

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// Get the fine-tuning numbers from the server.
  Future<void> _load() async {
    try {
      final rows = await widget.client.getAdvancedSettings();
      if (mounted) setState(() => _rows = rows.cast<Map<String, dynamic>>());
    } catch (_) {}
  }

  /// Save one number with PATCH /api/settings.
  Future<void> _save(String name, Object value) async {
    if (await guard(context, () => widget.client.patchSettings({name: value}), done: 'Saved')) await _load();
  }

  @override
  Widget build(BuildContext context) {
    final rows = _rows;
    final s = widget.client.settings;
    final changed = rows?.where((r) => r['value'] != r['default']).length ?? 0;
    final groups = <String, List<Map<String, dynamic>>>{};
    for (final r in rows ?? const <Map<String, dynamic>>[]) {
      groups.putIfAbsent(r['group'] as String, () => []).add(r);
    }
    return Scaffold(
      body: SafeArea(
        child: rows == null || s == null
            ? const Center(child: CircularProgressIndicator())
            : ListView(
                padding: const EdgeInsets.only(bottom: 24),
                children: [
                  PageHeader(
                    title: 'Advanced',
                    action: OutlinedButton.icon(
                      onPressed: changed == 0
                          ? null
                          : () async {
                              if (await guard(context, widget.client.resetAdvanced, done: 'All numbers are back to their defaults')) {
                                await _load();
                              }
                            },
                      icon: const Icon(Icons.restart_alt),
                      label: Text('Reset all ($changed changed)'),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                      const Text('For the team: fine-tuning numbers for testing with real road videos.',
                          style: TextStyle(color: Colors.black54)),
                      SectionCard(title: 'Cameras', icon: Icons.photo_camera_outlined, children: [
                        for (final p in positions)
                          _NumberRow(
                            title: '${cameraNames[p]} camera',
                            description: 'Detections per second, and whether this camera is checked at all',
                            value: (s['det_fps'] as Map)[p] as num,
                            unit: 'fps',
                            min: 0,
                            max: 30,
                            step: 1,
                            onSave: (v) => _save('det_fps', {...(s['det_fps'] as Map), p: v}),
                            trailing: Switch(
                              value: (s['camera_on'] as Map)[p] == true,
                              onChanged: (on) => _save('camera_on', {...(s['camera_on'] as Map), p: on}),
                            ),
                          ),
                      ]),
                      for (final MapEntry(key: group, value: list) in groups.entries)
                        SectionCard(title: group, children: [
                          for (final r in list)
                            r['unit'] == 'yes/no'
                                ? SwitchListTile(
                                    contentPadding: EdgeInsets.zero,
                                    title: Text(r['title'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
                                    subtitle: Text(r['description'] as String),
                                    value: r['value'] == true,
                                    onChanged: (v) => _save(r['name'] as String, v),
                                  )
                                : _NumberRow(
                                    title: r['title'] as String,
                                    description: r['description'] as String,
                                    value: r['value'] as num,
                                    defaultValue: r['default'] as num?,
                                    unit: r['unit'] as String,
                                    min: r['min'] as num,
                                    max: r['max'] as num,
                                    step: r['step'] as num,
                                    onSave: (v) => _save(r['name'] as String, v),
                                  ),
                        ]),
                    ]),
                  ),
                ],
              ),
      ),
    );
  }
}

/// One fine-tuning number with a slider.
class _NumberRow extends StatefulWidget {
  const _NumberRow({
    required this.title,
    required this.description,
    required this.value,
    required this.unit,
    required this.min,
    required this.max,
    required this.step,
    required this.onSave,
    this.defaultValue,
    this.trailing,
  });
  final String title, description, unit;
  final num value, min, max, step;
  final num? defaultValue;
  final ValueChanged<num> onSave;
  final Widget? trailing;

  @override
  State<_NumberRow> createState() => _NumberRowState();
}

/// Keeps the slider value while dragging.
class _NumberRowState extends State<_NumberRow> {
  late final TextEditingController _text = TextEditingController(text: '${widget.value}');
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    _focus.addListener(() {
      if (!_focus.hasFocus) _commit();
    });
  }

  @override
  void didUpdateWidget(_NumberRow old) {
    super.didUpdateWidget(old);
    if (old.value != widget.value && !_focus.hasFocus) _text.text = '${widget.value}';
  }

  @override
  void dispose() {
    _text.dispose();
    _focus.dispose();
    super.dispose();
  }

  /// Save the value once the slider is let go.
  void _commit() {
    final n = num.tryParse(_text.text.trim());
    if (n == null) {
      _text.text = '${widget.value}';
      return;
    }
    final v = clampToStep(n, widget.min, widget.max, widget.step);
    _text.text = '$v';
    if (v != widget.value) widget.onSave(v);
  }

  @override
  Widget build(BuildContext context) {
    final changed = widget.defaultValue != null && widget.value != widget.defaultValue;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Flexible(child: Text(widget.title, style: const TextStyle(fontWeight: FontWeight.w700))),
              if (changed)
                Padding(
                  padding: const EdgeInsets.only(left: 6),
                  child: Text('changed (default ${widget.defaultValue})',
                      style: const TextStyle(fontSize: 11, color: Color(0xFFC2410C), fontWeight: FontWeight.w700)),
                ),
            ]),
            Text('${widget.description} · ${widget.min} to ${widget.max}',
                style: const TextStyle(color: Colors.black54, fontSize: 12)),
          ]),
        ),
        SizedBox(
          width: 90,
          child: TextField(
            controller: _text,
            focusNode: _focus,
            textAlign: TextAlign.right,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: const InputDecoration(isDense: true, border: OutlineInputBorder()),
            onSubmitted: (_) => _focus.unfocus(),
          ),
        ),
        SizedBox(width: 40, child: Text(' ${widget.unit}', style: const TextStyle(color: Colors.black54))),
        if (widget.trailing != null) widget.trailing!,
      ]),
    );
  }
}
