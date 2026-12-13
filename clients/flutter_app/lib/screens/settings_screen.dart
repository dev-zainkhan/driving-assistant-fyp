// Slide 34: Settings (Voice & audio, Detection & alerts, System).

import 'package:flutter/material.dart';

import '../session.dart';
import '../widgets/common.dart';
import 'advanced_screen.dart';
import 'alerts_screen.dart';
import 'incidents_screen.dart';
import 'lane_setup_screen.dart';
import 'setup_screens.dart';
import 'start_screen.dart';
import 'status_screen.dart';

/// Settings (slide 34): voice and audio, and links to the other screens.
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, required this.session});
  final Session session;

  /// Open a settings page.
  void _open(BuildContext context, Widget page) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ClientBuilder(
          client: session.client,
          builder: (context, c) {
            final s = c.settings;
            if (s == null) return const Center(child: CircularProgressIndicator());
            final alerts = (s['alerts'] as Map).cast<String, dynamic>();
            return ListView(
              padding: const EdgeInsets.fromLTRB(0, 0, 0, 24),
              children: [
                const PageHeader(title: 'Settings'),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: SectionCard(title: 'Voice & audio', icon: Icons.volume_up_outlined, children: [
                              _SettingSlider(
                                label: 'Voice volume',
                                value: (s['volume'] as num).toDouble(),
                                min: 0,
                                max: 1,
                                divisions: 20,
                                show: (v) => '${(v * 100).round()}%',
                                onCommit: (v) => guard(context, () => c.patchSettings({'volume': v})),
                              ),
                              _SettingSlider(
                                label: 'Speech speed',
                                value: (s['speech_speed'] as num).toDouble(),
                                min: 0.5,
                                max: 2,
                                divisions: 15,
                                show: (v) => '${v.toStringAsFixed(1)}×',
                                onCommit: (v) => guard(context, () => c.patchSettings({'speech_speed': v})),
                              ),
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                value: s['beep'] == true,
                                title: const Text('Beep'),
                                onChanged: (v) => guard(context, () => c.patchSettings({'beep': v})),
                              ),
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                value: s['voice'] != false,
                                title: const Text('Voice assistance'),
                                onChanged: (v) => guard(context, () => c.patchSettings({'voice': v})),
                              ),
                            ]),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: SectionCard(title: 'Detection & alerts', icon: Icons.visibility_outlined, children: [
                              for (final a in alerts.values)
                                Padding(
                                  padding: const EdgeInsets.symmetric(vertical: 3),
                                  child: Row(children: [
                                    Expanded(child: Text(a['title'] as String)),
                                    Text(
                                      a['announce'] == true ? '${a['alert_at_m']} m' : 'Silent · ${a['alert_at_m']} m',
                                      style: TextStyle(
                                        fontWeight: FontWeight.w700,
                                        color: a['announce'] == true ? null : Colors.black45,
                                      ),
                                    ),
                                  ]),
                                ),
                              const SizedBox(height: 8),
                              OutlinedButton.icon(
                                onPressed: () => _open(context, AlertsScreen(client: c)),
                                icon: const Icon(Icons.tune),
                                label: const Text('Edit detection & alerts'),
                              ),
                            ]),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: SectionCard(title: 'System', icon: Icons.dns_outlined, children: [
                              _Row('Vision type', () => _open(context, VisionTypeScreen(session: session))),
                              _Row('Lane setup', () => _open(context, LaneSetupScreen(client: c))),
                              _Row('System status', () => _open(context, StatusScreen(client: c))),
                              _Row('Advanced', () => _open(context, AdvancedScreen(client: c))),
                              _Row('Saved incidents', () => _open(context, IncidentsScreen(session: session))),
                            ]),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        onPressed: () {
                          session.dispose();
                          Navigator.of(context)
                              .pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const StartScreen()), (_) => false);
                        },
                        icon: Icon(Icons.power_settings_new, color: Colors.red.shade700),
                        label: Text('Stop and change server', style: TextStyle(color: Colors.red.shade700)),
                      ),
                    ],
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// A link row to another settings page.
class _Row extends StatelessWidget {
  const _Row(this.title, this.onTap);
  final String title;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => ListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
        trailing: const Icon(Icons.chevron_right),
        onTap: onTap,
      );
}

/// Slider that shows the value while dragging and saves once the finger is lifted.
class _SettingSlider extends StatefulWidget {
  const _SettingSlider({
    required this.label,
    required this.value,
    required this.min,
    required this.max,
    required this.divisions,
    required this.show,
    required this.onCommit,
  });
  final String label;
  final double value, min, max;
  final int divisions;
  final String Function(double) show;
  final ValueChanged<double> onCommit;

  @override
  State<_SettingSlider> createState() => _SettingSliderState();
}

/// Keeps a slider value while dragging, saves when let go.
class _SettingSliderState extends State<_SettingSlider> {
  double? _drag;

  @override
  Widget build(BuildContext context) {
    final v = (_drag ?? widget.value).clamp(widget.min, widget.max);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        Text(widget.label, style: const TextStyle(fontWeight: FontWeight.w700)),
        const Spacer(),
        Text(widget.show(v)),
      ]),
      Slider(
        value: v,
        min: widget.min,
        max: widget.max,
        divisions: widget.divisions,
        onChanged: (n) => setState(() => _drag = n),
        onChangeEnd: (n) {
          setState(() => _drag = null);
          widget.onCommit(double.parse(n.toStringAsFixed(2)));
        },
      ),
    ]);
  }
}
