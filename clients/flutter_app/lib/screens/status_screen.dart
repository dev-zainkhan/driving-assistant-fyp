// System status: live numbers for every camera, the AI and the connection.
import 'package:flutter/material.dart';

import '../client.dart';
import '../protocol.dart';
import '../widgets/common.dart';

/// System status (slide 44): each camera's speed and delay, GPU and battery.
class StatusScreen extends StatelessWidget {
  const StatusScreen({super.key, required this.client});
  final DaClient client;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ClientBuilder(
          client: client,
          builder: (context, c) {
            final cams = (c.stats?['cameras'] as Map?) ?? const {};
            return ListView(
              padding: const EdgeInsets.only(bottom: 24),
              children: [
                const PageHeader(title: 'System status'),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    SectionCard(title: 'Server', icon: Icons.dns_outlined, children: [
                      _line('Address', c.baseUrl),
                      _line('Connection', c.connection),
                      _line('AI device', '${c.stats?['gpu'] ?? '-'}'),
                      _line('AI state', '${c.stats?['detector'] ?? '-'}'),
                      _line('Skipped AI steps', '${c.stats?['errors'] ?? 0}'),
                    ]),
                    Wrap(spacing: 12, runSpacing: 0, children: [
                      for (final p in positions)
                        SizedBox(
                          width: 300,
                          child: SectionCard(
                            title: '${cameraNames[p]} camera',
                            icon: Icons.photo_camera_outlined,
                            children: [
                              _line('Status', '${(cams[p] as Map?)?['status'] ?? c.cameras[p]}'),
                              _line('Pictures in', '${(cams[p] as Map?)?['in_fps'] ?? '-'} /s'),
                              _line('AI checks', '${(cams[p] as Map?)?['det_fps'] ?? '-'} /s'),
                              _line('Delay', '${(cams[p] as Map?)?['latency_ms'] ?? '-'} ms'),
                              _line('Source', '${(cams[p] as Map?)?['source'] ?? '-'} ${(cams[p] as Map?)?['video_name'] ?? ''}'),
                            ],
                          ),
                        ),
                    ]),
                  ]),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _line(String k, String v) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(children: [
          Expanded(child: Text(k, style: const TextStyle(color: Colors.black54))),
          Flexible(child: Text(v, textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700))),
        ]),
      );
}
