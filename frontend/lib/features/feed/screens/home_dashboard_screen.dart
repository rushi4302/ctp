import 'dart:async';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import '../../../core/constants/app_colors.dart';
import '../../auth/providers/auth_provider.dart';
import '../providers/report_provider.dart';
import '../../../shared/models/report_model.dart';
import '../../../shared/utils/complaint_presentation.dart';

class HomeDashboardScreen extends ConsumerStatefulWidget {
  const HomeDashboardScreen({super.key});

  @override
  ConsumerState<HomeDashboardScreen> createState() => _HomeDashboardScreenState();
}

class _HomeDashboardScreenState extends ConsumerState<HomeDashboardScreen> {
  final _searchController = TextEditingController();
  Timer? _searchDebounce;
  final List<String> _categories = [
    'All',
    'Pothole/Road Damage',
    'Garbage',
    'Flooding / Waterlogging',
    'Drainage Problem',
    'Water Leakage',
    'Streetlight Issue',
    'Traffic Issue',
    'Other',
  ];

  void _onSearchChanged(String value) {
    _searchDebounce?.cancel();
    _searchDebounce = Timer(const Duration(milliseconds: 350), () {
      ref.read(reportListProvider.notifier).searchReports(value.trim());
    });
  }

  @override
  void dispose() {
    _searchDebounce?.cancel();
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final reportState = ref.watch(reportListProvider);
    final authState = ref.watch(authProvider);
    final user = authState.user;
    final isCompact = MediaQuery.sizeOf(context).width < 760;

    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        title: const Text(
          'Civic Intelligence',
          style: TextStyle(fontWeight: FontWeight.bold),
        ),
        actions: isCompact
            ? [
                PopupMenuButton<String>(
                  tooltip: 'More options',
                  onSelected: (value) async {
                    switch (value) {
                      case 'profile':
                        context.push('/profile');
                        break;
                      case 'admin':
                        context.push('/municipality');
                        break;
                      case 'signout':
                        await ref.read(authProvider.notifier).logout();
                        if (context.mounted) context.go('/login');
                        break;
                    }
                  },
                  itemBuilder: (context) => [
                    const PopupMenuItem(value: 'profile', child: ListTile(leading: Icon(Icons.person_outline), title: Text('Profile'), contentPadding: EdgeInsets.zero)),
                    if (user != null && user.isMunicipality)
                      const PopupMenuItem(value: 'admin', child: ListTile(leading: Icon(Icons.admin_panel_settings_outlined), title: Text('Municipal dashboard'), contentPadding: EdgeInsets.zero)),
                    const PopupMenuItem(value: 'signout', child: ListTile(leading: Icon(Icons.logout), title: Text('Sign out'), contentPadding: EdgeInsets.zero)),
                  ],
                ),
              ]
            : [
          IconButton(
            icon: const Icon(Icons.account_circle_outlined),
            tooltip: 'Profile',
            onPressed: () => context.push('/profile'),
          ),
          TextButton.icon(
            icon: const Icon(Icons.assignment_outlined),
            label: const Text('My reports'),
            onPressed: () => context.push('/my-reports'),
          ),
          TextButton.icon(
            icon: const Icon(Icons.map_outlined),
            label: const Text('Issue map'),
            onPressed: () => context.push('/map'),
          ),
          TextButton.icon(
            icon: const Icon(Icons.query_stats_outlined),
            label: const Text('Transparency'),
            onPressed: () => context.push('/transparency'),
          ),
          if (user != null && user.isMunicipality)
            TextButton.icon(
              icon: const Icon(Icons.admin_panel_settings_outlined),
              label: const Text('Municipal dashboard'),
              onPressed: () => context.push('/municipality'),
            ),
          const SizedBox(width: 8),
          IconButton(
            icon: const Icon(Icons.logout),
            tooltip: 'Sign Out',
            onPressed: () async {
              await ref.read(authProvider.notifier).logout();
              if (mounted) context.go('/login');
            },
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => ref.read(reportListProvider.notifier).fetchReports(),
        child: Column(
          children: [
            // Welcome Header
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
              decoration: const BoxDecoration(color: Color(0xFFEAF3F2)),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Welcome, ${user?.fullName ?? "Citizen"}',
                    style: const TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Report local issues and follow each recorded update.',
                    style: TextStyle(color: AppColors.textSecondary, fontSize: 13),
                  ),
                ],
              ),
            ),

            Padding(
              padding: const EdgeInsets.fromLTRB(16, 14, 16, 4),
              child: TextField(
                controller: _searchController,
                onChanged: _onSearchChanged,
                decoration: InputDecoration(
                  hintText: 'Search civic reports',
                  prefixIcon: const Icon(Icons.search),
                  suffixIcon: IconButton(
                    tooltip: 'Clear search',
                    onPressed: () {
                      _searchController.clear();
                      _onSearchChanged('');
                    },
                    icon: const Icon(Icons.clear),
                  ),
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
                ),
              ),
            ),

            Padding(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 2),
              child: Row(
                children: [
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Community reports', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: AppColors.textPrimary)),
                        SizedBox(height: 3),
                        Text('Browse issues and follow recorded updates', style: TextStyle(fontSize: 13, color: AppColors.textSecondary)),
                      ],
                    ),
                  ),
                  if (reportState.isLoading && reportState.reports.isNotEmpty)
                    const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)),
                ],
              ),
            ),

            // Category Filter Chips
            Container(
              height: 52,
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: ListView.separated(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                scrollDirection: Axis.horizontal,
                itemCount: _categories.length,
                separatorBuilder: (_, __) => const SizedBox(width: 8),
                itemBuilder: (context, index) {
                  final cat = _categories[index];
                  final isSelected = cat == 'All'
                      ? reportState.selectedCategory == null
                      : reportState.selectedCategory == cat;

                  return FilterChip(
                    label: Text(cat),
                    selected: isSelected,
                    selectedColor: AppColors.primary.withOpacity(0.15),
                    checkmarkColor: AppColors.primary,
                    labelStyle: TextStyle(
                      color: isSelected ? AppColors.primary : AppColors.textPrimary,
                      fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
                      fontSize: 12,
                    ),
                    onSelected: (_) {
                      ref
                          .read(reportListProvider.notifier)
                          .filterCategory(cat == 'All' ? null : cat);
                    },
                  );
                },
              ),
            ),
            SizedBox(
              height: 52,
              child: ListView(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                children: [
                  for (final entry in const [
                    ('All statuses', null),
                    ('Submitted', 'SUBMITTED'),
                    ('Verified', 'VERIFIED'),
                    ('In progress', 'IN_PROGRESS'),
                    ('Resolved', 'RESOLVED'),
                  ])
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: FilterChip(
                        label: Text(entry.$1),
                        selected: reportState.selectedStatus == entry.$2,
                        labelStyle: TextStyle(
                          color: reportState.selectedStatus == entry.$2
                              ? AppColors.primaryDark
                              : AppColors.textPrimary,
                          fontSize: 12,
                          fontWeight: reportState.selectedStatus == entry.$2
                              ? FontWeight.w600
                              : FontWeight.w500,
                        ),
                        selectedColor: AppColors.primary.withOpacity(0.15),
                        onSelected: (_) => ref.read(reportListProvider.notifier).filterStatus(entry.$2),
                      ),
                    ),
                ],
              ),
            ),

            // Reports List
            Expanded(
              child: reportState.errorMessage != null && reportState.reports.isEmpty
                  ? Center(
                      child: Column(mainAxisSize: MainAxisSize.min, children: [
                        Text(reportState.errorMessage!, textAlign: TextAlign.center),
                        const SizedBox(height: 8),
                        FilledButton(onPressed: () => ref.read(reportListProvider.notifier).fetchReports(), child: const Text('Retry')),
                      ]),
                    )
                  : reportState.isLoading && reportState.reports.isEmpty
                  ? const Center(child: CircularProgressIndicator())
                  : reportState.reports.isEmpty
                      ? Center(
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Icon(Icons.inbox_outlined, size: 64, color: Colors.grey.shade400),
                              const SizedBox(height: 12),
                              Text(
                                'No civic reports found.',
                                style: TextStyle(color: Colors.grey.shade600, fontSize: 16),
                              ),
                            ],
                          ),
                        )
                      : GridView.builder(
                          padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
                          gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                            maxCrossAxisExtent: 440,
                            mainAxisExtent: 392,
                            crossAxisSpacing: 16,
                            mainAxisSpacing: 16,
                          ),
                          itemCount: reportState.reports.length,
                          itemBuilder: (context, index) {
                            final report = reportState.reports[index];
                            return _ReportCard(report: report);
                          },
                        ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: isCompact
          ? NavigationBar(
              selectedIndex: 0,
              onDestinationSelected: (index) {
                switch (index) {
                  case 0:
                    break;
                  case 1:
                    context.push('/map');
                    break;
                  case 2:
                    context.push('/my-reports');
                    break;
                  case 3:
                    context.push('/transparency');
                    break;
                }
              },
              destinations: const [
                NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
                NavigationDestination(icon: Icon(Icons.map_outlined), label: 'Map'),
                NavigationDestination(icon: Icon(Icons.assignment_outlined), label: 'My reports'),
                NavigationDestination(icon: Icon(Icons.query_stats_outlined), label: 'Public data'),
              ],
            )
          : null,
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => context.push('/create-report'),
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        icon: const Icon(Icons.add_a_photo),
        label: const Text('Report Issue', style: TextStyle(fontWeight: FontWeight.bold)),
      ),
    );
  }
}

class _ReportCard extends ConsumerWidget {
  final ReportModel report;
  const _ReportCard({required this.report});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final statusColor = AppColors.getStatusColor(report.status);

    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: AppColors.border),
      ),
      elevation: 0,
      child: InkWell(
        onTap: () => context.push('/reports/${report.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SizedBox(
              height: 170,
              child: Stack(
                fit: StackFit.expand,
                children: [
                  if (report.media.isNotEmpty)
                    CachedNetworkImage(
                      imageUrl: report.media.first.fullUrl,
                      fit: BoxFit.cover,
                      placeholder: (_, __) => Container(color: Colors.grey.shade200),
                      errorWidget: (_, __, ___) => Container(
                        color: Colors.grey.shade100,
                        child: const Icon(Icons.broken_image_outlined, color: Colors.grey),
                      ),
                    )
                  else
                    Container(
                      color: AppColors.primary.withOpacity(0.08),
                      child: const Icon(Icons.photo_outlined, size: 40, color: AppColors.primary),
                    ),
                  Positioned(
                    left: 10,
                    top: 10,
                    child: _pill(humanizeStatus(report.status), statusColor, filled: true),
                  ),
                  if (report.relatedReportCount > 1)
                    Positioned(
                      right: 10,
                      top: 10,
                      child: _pill('${report.relatedReportCount} citizens reported', Colors.deepPurple, filled: true,
                          icon: Icons.groups_2_outlined),
                    ),
                  if (report.isSynthetic)
                    Positioned(
                      right: 10,
                      bottom: 10,
                      child: _pill('Demo data', Colors.black87, filled: true),
                    ),
                ],
              ),
            ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(14, 12, 14, 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Flexible(child: _pill(report.category, AppColors.primary)),
                        const SizedBox(width: 6),
                        _pill(humanizeStatus(report.severity), AppColors.getSeverityColor(report.severity)),
                        const Spacer(),
                        Text(
                          DateFormat('d MMM yyyy').format(report.createdAt.toLocal()),
                          style: const TextStyle(fontSize: 11, color: AppColors.textSecondary),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      presentComplaintTitle(report.title, isSynthetic: report.isSynthetic),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                        color: AppColors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      presentComplaintDescription(report.description, isSynthetic: report.isSynthetic),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
                    ),
                    const Spacer(),
                    Row(
                      children: [
                        const Icon(Icons.location_on_outlined, size: 14, color: AppColors.textSecondary),
                        const SizedBox(width: 4),
                        Expanded(
                          child: Text(
                            report.locality ??
                                report.address ??
                                '${report.latitude.toStringAsFixed(4)}, ${report.longitude.toStringAsFixed(4)}',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
                          ),
                        ),
                        Text('#${report.id}', style: const TextStyle(fontSize: 11, color: AppColors.textSecondary)),
                        const SizedBox(width: 8),
                        InkWell(
                          borderRadius: BorderRadius.circular(20),
                          onTap: () => ref.read(reportListProvider.notifier).toggleUpvote(report.id),
                          child: Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
                            child: Row(
                              children: [
                                Icon(
                                  report.hasUpvoted ? Icons.thumb_up : Icons.thumb_up_outlined,
                                  size: 16,
                                  color: report.hasUpvoted ? AppColors.primary : AppColors.textSecondary,
                                ),
                                const SizedBox(width: 4),
                                Text(
                                  report.upvotesCount.toString(),
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.bold,
                                    color: report.hasUpvoted ? AppColors.primary : AppColors.textSecondary,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _pill(String text, Color color, {bool filled = false, IconData? icon}) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: filled ? color.withOpacity(0.9) : color.withOpacity(0.1),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 13, color: filled ? Colors.white : color),
            const SizedBox(width: 4),
          ],
          Flexible(
            child: Text(
              text,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: filled ? Colors.white : color,
                fontSize: 11,
                fontWeight: FontWeight.bold,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
