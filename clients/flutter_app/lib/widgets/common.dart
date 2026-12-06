import 'package:flutter/material.dart';

import '../client.dart';

/// Page header used by every settings screen: back button, title, optional action on the right.
class PageHeader extends StatelessWidget {
  const PageHeader({super.key, required this.title, this.onBack, this.action, this.kicker});
  final String title;
  final String? kicker;
  final VoidCallback? onBack;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
      child: Row(
        children: [
          IconButton.outlined(
            onPressed: onBack ?? () => Navigator.of(context).maybePop(),
            icon: const Icon(Icons.arrow_back),
            style: IconButton.styleFrom(backgroundColor: Colors.white, side: const BorderSide(color: Colors.black12)),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                if (kicker != null)
                  Text(kicker!,
                      style: const TextStyle(fontSize: 12, letterSpacing: 2, fontWeight: FontWeight.w800, color: Colors.black54)),
                Text(title, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w900)),
              ],
            ),
          ),
          if (action != null) action!,
        ],
      ),
    );
  }
}

/// White rounded card with an optional title.
class SectionCard extends StatelessWidget {
  const SectionCard({super.key, this.title, this.icon, required this.children});
  final String? title;
  final IconData? icon;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (title != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(children: [
                  if (icon != null) ...[Icon(icon, size: 20, color: Theme.of(context).colorScheme.primary), const SizedBox(width: 8)],
                  Text(title!, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                ]),
              ),
            ...children,
          ],
        ),
      ),
    );
  }
}

/// Run a server call and show a short message if it fails ("Not saved: ...").
Future<bool> guard(BuildContext context, Future<void> Function() action, {String? done}) async {
  final messenger = ScaffoldMessenger.of(context);
  try {
    await action();
    if (done != null) messenger.showSnackBar(SnackBar(content: Text(done), duration: const Duration(seconds: 2)));
    return true;
  } on ApiError catch (e) {
    messenger.showSnackBar(SnackBar(content: Text('Not saved: ${e.message}'), backgroundColor: Colors.red.shade700));
  } catch (e) {
    messenger.showSnackBar(SnackBar(content: Text('Not saved: $e'), backgroundColor: Colors.red.shade700));
  }
  return false;
}

/// Rebuilds when the client's state changes (warnings, cameras, settings, stats, connection).
class ClientBuilder extends StatelessWidget {
  const ClientBuilder({super.key, required this.client, required this.builder});
  final DaClient client;
  final Widget Function(BuildContext context, DaClient client) builder;

  @override
  Widget build(BuildContext context) => ListenableBuilder(listenable: client, builder: (c, _) => builder(c, client));
}
