import 'package:flutter/material.dart';

import '../../../core/constants/app_colors.dart';

/// Database-driven civic intelligence panels for the public dashboard.
/// Every value comes from `/transparency/stats`; nothing is computed or
/// invented client-side beyond simple formatting.
class TransparencyInsights extends StatelessWidget {
  final Map<String, dynamic> stats;
  const TransparencyInsights({super.key, required this.stats});

  int _int(String key) => (stats[key] as num?)?.toInt() ?? 0;

  String _hours(dynamic value) {
    final hours = (value as num?)?.toDouble();
    if (hours == null) return 'No data';
    if (hours < 48) return '${hours.toStringAsFixed(1)} h';
    return '${(hours / 24).toStringAsFixed(1)} days';
  }

  @override
  Widget build(BuildContext context) {
    final totalIssues = _int('total_unique_civic_issues');
    if (totalIssues == 0) {
      return const _Panel(
        title: 'Civic activity',
        child: Padding(
          padding: EdgeInsets.symmetric(vertical: 16),
          child: Text('No civic issues have been recorded for this selection yet.'),
        ),
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _kpis(),
        const SizedBox(height: 16),
        _Panel(
          title: 'Issue status',
          subtitle: 'Unique civic issues by workflow stage',
          child: _statusBar(),
        ),
        const SizedBox(height: 16),
        LayoutBuilder(
          builder: (context, constraints) {
            final wide = constraints.maxWidth > 820;
            final category = _Panel(
              title: 'Issues by category',
              child: _bars(_mapOf('category_distribution'), AppColors.primary),
            );
            final ageing = _Panel(
              title: 'Open issue ageing',
              subtitle: 'How long unresolved issues have been waiting',
              child: _bars(
                _mapOf('pending_ageing'),
                AppColors.statusInProgress,
                keepOrder: true,
              ),
            );
            return wide
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: category),
                      const SizedBox(width: 16),
                      Expanded(child: ageing),
                    ],
                  )
                : Column(children: [category, const SizedBox(height: 16), ageing]);
          },
        ),
        const SizedBox(height: 16),
        _Panel(
          title: 'Department performance',
          subtitle: 'Workload and outcomes by assigned department',
          child: _departments(),
        ),
        const SizedBox(height: 16),
        _Panel(
          title: 'Hotspots',
          subtitle: 'Localities with the most open issues (citizen identities are never shown)',
          child: _hotspots(),
        ),
      ],
    );
  }

  Map<String, int> _mapOf(String key) {
    final raw = stats[key];
    if (raw is! Map) return {};
    return raw.map((k, v) => MapEntry(k.toString(), (v as num?)?.toInt() ?? 0));
  }

  Widget _kpis() {
    final duplicates = _int('duplicate_reports_linked');
    final cards = [
      _Kpi('Citizen reports', '${_int('total_valid_reports')}', Icons.campaign_outlined, AppColors.secondary,
          'Individual submissions, including duplicates'),
      _Kpi('Unique civic issues', '${_int('total_unique_civic_issues')}', Icons.hub_outlined, Colors.indigo,
          'Real-world problems after duplicate linking'),
      _Kpi('Duplicate reports linked', '$duplicates', Icons.merge_type, Colors.deepPurple,
          '${_int('multi_report_issues_count')} issues have more than one report'),
      _Kpi('Resolution rate', '${stats['resolution_rate'] ?? 0}%', Icons.task_alt, AppColors.statusResolved,
          'Resolved or closed issues / all issues'),
      _Kpi('Avg first response', _hours(stats['average_response_hours']), Icons.timer_outlined, Colors.teal,
          'Time until first municipal action (${_int('response_time_sample_size')} issues)'),
      _Kpi('Avg resolution time', _hours(stats['average_resolution_hours']), Icons.build_circle_outlined,
          Colors.blueGrey, 'Submission to resolution'),
      _Kpi('High / critical issues', '${_int('high_critical_issues')}', Icons.priority_high, AppColors.severityCritical,
          'All statuses'),
      _Kpi('Possible recurrences', '${_int('recurring_issues_count')}', Icons.replay, Colors.brown,
          'New issues at a recently resolved spot'),
    ];
    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth > 1000 ? 4 : constraints.maxWidth > 560 ? 2 : 1;
        final width = (constraints.maxWidth - (columns - 1) * 12) / columns;
        return Wrap(
          spacing: 12,
          runSpacing: 12,
          children: cards.map((card) => SizedBox(width: width, child: card)).toList(),
        );
      },
    );
  }

  Widget _statusBar() {
    final parts = [
      ('Pending', _int('pending_issues'), AppColors.statusSubmitted),
      ('Assigned', _int('assigned_issues'), AppColors.statusVerified),
      ('In progress', _int('in_progress_issues'), AppColors.statusInProgress),
      ('Resolved', _int('resolved_issues'), AppColors.statusResolved),
      ('Closed', _int('closed_issues'), const Color(0xFF166534)),
    ];
    final total = parts.fold<int>(0, (sum, p) => sum + p.$2);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: SizedBox(
            height: 22,
            child: Row(
              children: [
                for (final p in parts)
                  if (p.$2 > 0)
                    Expanded(
                      flex: p.$2,
                      child: Tooltip(
                        message: '${p.$1}: ${p.$2}',
                        child: Container(color: p.$3),
                      ),
                    ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 10),
        Wrap(
          spacing: 16,
          runSpacing: 6,
          children: [
            for (final p in parts)
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(width: 10, height: 10, decoration: BoxDecoration(color: p.$3, shape: BoxShape.circle)),
                  const SizedBox(width: 6),
                  Text(
                    '${p.$1} ${p.$2}${total > 0 ? ' (${(p.$2 * 100 / total).toStringAsFixed(0)}%)' : ''}',
                    style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
                  ),
                ],
              ),
          ],
        ),
      ],
    );
  }

  Widget _bars(Map<String, int> values, Color color, {bool keepOrder = false}) {
    if (values.isEmpty || values.values.every((v) => v == 0)) {
      return const Text('No data for this selection.', style: TextStyle(color: AppColors.textSecondary));
    }
    final entries = values.entries.toList();
    if (!keepOrder) entries.sort((a, b) => b.value.compareTo(a.value));
    final maxValue = entries.map((e) => e.value).reduce((a, b) => a > b ? a : b);
    return Column(
      children: [
        for (final entry in entries)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Row(
              children: [
                SizedBox(
                  width: 150,
                  child: Text(entry.key, style: const TextStyle(fontSize: 12), overflow: TextOverflow.ellipsis),
                ),
                Expanded(
                  child: LayoutBuilder(
                    builder: (context, c) => Align(
                      alignment: Alignment.centerLeft,
                      child: Container(
                        height: 14,
                        width: maxValue == 0 ? 0 : c.maxWidth * entry.value / maxValue,
                        decoration: BoxDecoration(
                          color: color.withOpacity(0.85),
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                    ),
                  ),
                ),
                SizedBox(
                  width: 32,
                  child: Text('${entry.value}',
                      textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w600)),
                ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _departments() {
    final rows = (stats['department_performance'] as List?)?.cast<Map>() ?? const [];
    if (rows.isEmpty) {
      return const Text('No department assignments yet.', style: TextStyle(color: AppColors.textSecondary));
    }
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        headingRowHeight: 36,
        dataRowMinHeight: 36,
        dataRowMaxHeight: 40,
        columns: const [
          DataColumn(label: Text('Department')),
          DataColumn(label: Text('Issues'), numeric: true),
          DataColumn(label: Text('Open'), numeric: true),
          DataColumn(label: Text('Resolved'), numeric: true),
          DataColumn(label: Text('Resolution rate'), numeric: true),
          DataColumn(label: Text('Avg resolution')),
        ],
        rows: [
          for (final row in rows)
            DataRow(cells: [
              DataCell(Text('${row['department']}')),
              DataCell(Text('${row['total']}')),
              DataCell(Text('${row['open']}')),
              DataCell(Text('${row['resolved']}')),
              DataCell(Text('${row['resolution_rate']}%')),
              DataCell(Text(_hours(row['average_resolution_hours']))),
            ]),
        ],
      ),
    );
  }

  Widget _hotspots() {
    final rows = (stats['hotspots'] as List?)?.cast<Map>() ?? const [];
    if (rows.isEmpty) {
      return const Text('No open issues.', style: TextStyle(color: AppColors.textSecondary));
    }
    return Column(
      children: [
        for (final (index, row) in rows.indexed)
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            leading: CircleAvatar(
              radius: 14,
              backgroundColor: index == 0 ? AppColors.severityCritical : AppColors.primary.withOpacity(0.15),
              child: Text('${index + 1}',
                  style: TextStyle(fontSize: 12, color: index == 0 ? Colors.white : AppColors.primaryDark)),
            ),
            title: Text('${row['locality']}'),
            subtitle: Text('${row['reports']} citizen reports · ${row['high_critical']} high/critical'),
            trailing: Text('${row['open_issues']} open',
                style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.textPrimary)),
          ),
      ],
    );
  }
}

class _Kpi extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;
  final Color color;
  final String hint;
  const _Kpi(this.label, this.value, this.icon, this.color, this.hint);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: color.withOpacity(0.1), borderRadius: BorderRadius.circular(10)),
            child: Icon(icon, color: color, size: 22),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(value, style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: color)),
                Text(label, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                Text(hint,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 11, color: AppColors.textSecondary)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Panel extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget child;
  const _Panel({required this.title, this.subtitle, required this.child});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: AppColors.textPrimary)),
          if (subtitle != null) ...[
            const SizedBox(height: 2),
            Text(subtitle!, style: const TextStyle(fontSize: 12, color: AppColors.textSecondary)),
          ],
          const SizedBox(height: 12),
          child,
        ],
      ),
    );
  }
}

/// Plain-language explanation of the Civic Health Index formula.
class CivicHealthIndexExplainer extends StatelessWidget {
  const CivicHealthIndexExplainer({super.key});

  static const _components = [
    ('Resolution (R) · 30%', 'Share of issues that are resolved or closed.'),
    ('Handling / response (H) · 20%', 'Share of issues the municipality has acted on (assigned, in progress, resolved or closed).'),
    ('Severity health (S) · 25%', '100 minus a penalty for unresolved critical (25 points each) and high (10 points each) issues, averaged over all issues.'),
    ('Pending-age health (A) · 15%', '100 minus the percentage of issues still pending after more than 7 days.'),
    ('Recurrence health (Cr) · 10%', '100 minus 30 × the share of issues with several reports, kept between 50 and 100.'),
  ];

  @override
  Widget build(BuildContext context) {
    return Theme(
      data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
      child: ExpansionTile(
        tilePadding: EdgeInsets.zero,
        title: const Text('How is the Civic Health Index calculated?',
            style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
        childrenPadding: const EdgeInsets.only(bottom: 8),
        expandedCrossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SelectableText('CHI = 0.30 R + 0.20 H + 0.25 S + 0.15 A + 0.10 Cr   (each component 0–100)',
              style: TextStyle(fontFamily: 'monospace', fontSize: 13)),
          const SizedBox(height: 8),
          for (final c in _components)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 3),
              child: RichText(
                text: TextSpan(
                  style: const TextStyle(fontSize: 12, color: AppColors.textPrimary),
                  children: [
                    TextSpan(text: '${c.$1}: ', style: const TextStyle(fontWeight: FontWeight.bold)),
                    TextSpan(text: c.$2),
                  ],
                ),
              ),
            ),
          const SizedBox(height: 6),
          const Text(
            'The score is withheld when fewer than 5 issues exist in the selected area. It is a project-defined '
            'indicator for this academic platform, not an official or independently validated municipal rating.',
            style: TextStyle(fontSize: 12, color: AppColors.textSecondary, fontStyle: FontStyle.italic),
          ),
        ],
      ),
    );
  }
}
