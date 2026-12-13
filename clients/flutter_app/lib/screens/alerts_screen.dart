// Slide 35: for each object, detect it, announce it, at what distance, and whether to show text.
import 'package:flutter/material.dart';

import '../client.dart';
import '../widgets/common.dart';

/// Next value for the minus / plus buttons, kept inside the object's min..max.
num stepDistance(Map a, int dir) =>
    ((a['alert_at_m'] as num).round() + dir).clamp(a['min_m'] as num, a['max_m'] as num);

/// Detection and alerts (slide 35): per object detect, announce and alert distance.
class AlertsScreen extends StatelessWidget {
  const AlertsScreen({super.key, required this.client});
  final DaClient client;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ClientBuilder(
          client: client,
          builder: (context, c) {
            final alerts = ((c.settings?['alerts'] as Map?) ?? const {}).cast<String, dynamic>();
            final allRecommended = alerts.values.every((a) => a['alert_at_m'] == a['recommended_m']);
            /// Change one object's settings on the server.
            void set(String name, Map<String, dynamic> change) => guard(context, () => c.patchSettings({
                  'alerts': {name: change}
                }));
            return ListView(
              padding: const EdgeInsets.only(bottom: 24),
              children: [
                PageHeader(
                  title: 'Detection & alerts',
                  action: OutlinedButton.icon(
                    onPressed: allRecommended ? null : () => guard(context, c.resetAlerts),
                    icon: const Icon(Icons.restart_alt),
                    label: const Text('Reset to recommended'),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Card(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Table(
                        columnWidths: const {
                          0: FlexColumnWidth(3),
                          1: FlexColumnWidth(1),
                          2: FlexColumnWidth(1),
                          3: FlexColumnWidth(2),
                          4: FlexColumnWidth(1),
                        },
                        defaultVerticalAlignment: TableCellVerticalAlignment.middle,
                        children: [
                          const TableRow(children: [
                            _Head('Object'),
                            _Head('Detect'),
                            _Head('Announce'),
                            _Head('Alert at'),
                            _Head('Show text'),
                          ]),
                          for (final MapEntry(key: name, value: a) in alerts.entries)
                            TableRow(children: [
                              Padding(
                                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                                child: Wrap(spacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                                  Text(a['title'] as String,
                                      style: TextStyle(
                                          fontWeight: FontWeight.w800, color: a['detect'] == true ? null : Colors.black38)),
                                  if (a['is_safety'] == true) const _Badge('Safety', Colors.red),
                                  if ((a['phase'] as num? ?? 1) > 1) const _Badge('Later', Colors.grey),
                                ]),
                              ),
                              Checkbox(value: a['detect'] == true, onChanged: (v) => set(name, {'detect': v})),
                              Checkbox(value: a['announce'] == true, onChanged: (v) => set(name, {'announce': v})),
                              Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                                IconButton.outlined(
                                  onPressed: (a['alert_at_m'] as num) <= (a['min_m'] as num)
                                      ? null
                                      : () => set(name, {'alert_at_m': stepDistance(a, -1)}),
                                  icon: const Icon(Icons.remove),
                                ),
                                SizedBox(
                                  width: 52,
                                  child: Text('${(a['alert_at_m'] as num).round()} m',
                                      textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w800)),
                                ),
                                IconButton.outlined(
                                  onPressed: (a['alert_at_m'] as num) >= (a['max_m'] as num)
                                      ? null
                                      : () => set(name, {'alert_at_m': stepDistance(a, 1)}),
                                  icon: const Icon(Icons.add),
                                ),
                              ]),
                              Checkbox(value: a['show_text'] == true, onChanged: (v) => set(name, {'show_text': v})),
                            ]),
                        ],
                      ),
                    ),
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

/// A row title.
class _Head extends StatelessWidget {
  const _Head(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        child: Text(text, style: const TextStyle(fontWeight: FontWeight.w800, color: Colors.black54)),
      );
}

/// The "Safety" badge.
class _Badge extends StatelessWidget {
  const _Badge(this.text, this.color);
  final String text;
  final Color color;
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(6)),
        child: Text(text, style: TextStyle(fontSize: 11, color: color, fontWeight: FontWeight.w700)),
      );
}
