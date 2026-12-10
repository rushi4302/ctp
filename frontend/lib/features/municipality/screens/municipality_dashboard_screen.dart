import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/services/civic_issue_service.dart';
import '../../../core/services/location_service.dart';
import '../../auth/providers/auth_provider.dart';
import '../../../shared/models/civic_issue_model.dart';
import '../../../shared/utils/complaint_presentation.dart';
import 'civic_issue_detail_screen.dart';

class MunicipalityDashboardScreen extends ConsumerStatefulWidget {
  const MunicipalityDashboardScreen({super.key});

  @override
  ConsumerState<MunicipalityDashboardScreen> createState() => _MunicipalityDashboardScreenState();
}

class _MunicipalityDashboardScreenState extends ConsumerState<MunicipalityDashboardScreen> {
  final _civicIssueService = CivicIssueService();

  bool _isLoading = true;
  String? _loadError;
  List<CivicIssueModel> _allIssues = [];
  String? _statusFilter;
  String? _categoryFilter;
  String? _localityFilter;
  String _search = '';
  final _searchController = TextEditingController();
  String _sort = 'newest';

  static const departments = [
    'Road Maintenance',
    'Solid Waste Management',
    'Storm Water Drainage',
    'Electrical (Street Lighting)',
    'Water Supply',
    'Traffic Engineering',
    'Public Works',
  ];

  static const _transitions = {
    'PENDING': ['ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'],
    'ASSIGNED': ['IN_PROGRESS', 'RESOLVED', 'CLOSED'],
    'IN_PROGRESS': ['RESOLVED', 'CLOSED'],
    'RESOLVED': ['IN_PROGRESS', 'CLOSED'],
    'CLOSED': ['PENDING'],
  };

  static const _severityRank = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3};

  List<CivicIssueModel> get _issues {
    final q = _search.trim().toLowerCase();
    final list = _allIssues.where((i) {
      if (_statusFilter != null && i.status != _statusFilter) return false;
      if (_categoryFilter != null && i.category != _categoryFilter) return false;
      if (_localityFilter != null && (i.locality ?? '') != _localityFilter) return false;
      if (q.isNotEmpty) {
        final hay = '#${i.id} ${i.title} ${i.description} ${i.address ?? ''} ${i.locality ?? ''} ${i.assignedDepartmentId ?? ''}'.toLowerCase();
        if (!hay.contains(q)) return false;
      }
      return true;
    }).toList();
    switch (_sort) {
      case 'reports':
        list.sort((a, b) => b.reportCount.compareTo(a.reportCount));
      case 'severity':
        list.sort((a, b) => (_severityRank[a.severity] ?? 9).compareTo(_severityRank[b.severity] ?? 9));
      case 'oldest':
        list.sort((a, b) => a.createdAt.compareTo(b.createdAt));
      default:
        list.sort((a, b) => b.createdAt.compareTo(a.createdAt));
    }
    return list;
  }

  int _countStatus(String status) => _allIssues.where((i) => i.status == status).length;

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _loadDashboard();
  }

  Future<void> _loadDashboard() async {
    setState(() {
      _isLoading = true;
      _loadError = null;
    });
    try {
      final issues = await _civicIssueService.getCivicIssues(limit: 500);
      if (!mounted) return;
      setState(() {
        _allIssues = issues;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _loadError = error.toString();
      });
    }
  }

  Future<void> _assignDepartment(CivicIssueModel issue) async {
    final departmentController = TextEditingController(
      text: issue.assignedDepartmentId ?? '',
    );
    final notesController = TextEditingController();
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('Assign issue #${issue.id}'),
        content: SizedBox(
          width: 420,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(presentComplaintTitle(issue.title, isSynthetic: issue.isSynthetic),
                  style: const TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(height: 12),
              DropdownButtonFormField<String>(
                value: departments.contains(departmentController.text) ? departmentController.text : null,
                decoration: const InputDecoration(labelText: 'Department', border: OutlineInputBorder()),
                items: [for (final d in departments) DropdownMenuItem(value: d, child: Text(d))],
                onChanged: (value) => departmentController.text = value ?? '',
              ),
              const SizedBox(height: 12),
              TextField(
                controller: notesController,
                maxLines: 2,
                decoration: const InputDecoration(labelText: 'Assignment note (optional)', border: OutlineInputBorder()),
              ),
              const SizedBox(height: 8),
              const Text('Assigning moves a pending issue to "Assigned" and is recorded in the issue history.',
                  style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(dialogContext, true), child: const Text('Save assignment')),
        ],
      ),
    );
    if (confirmed != true || departmentController.text.trim().isEmpty) {
      departmentController.dispose();
      notesController.dispose();
      return;
    }
    try {
      await _civicIssueService.assignDepartment(
        issue.id,
        department: departmentController.text,
        notes: notesController.text,
      );
      await _loadDashboard();
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Department assignment saved.')));
    } catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Assignment failed: $error')));
    } finally {
      departmentController.dispose();
      notesController.dispose();
    }
  }

  void _showStatusDialog(CivicIssueModel issue) {
    final nextStatuses = _transitions[issue.status] ?? const <String>[];
    if (nextStatuses.isEmpty) return;
    String selectedStatus = nextStatuses.first;
    final commentCtrl = TextEditingController();
    XFile? evidenceImage;
    Uint8List? evidenceImageBytes;
    CivicLocationData? resolutionLocation;
    DateTime? resolutionTimestamp;
    bool isSubmitting = false;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (context, setDialogState) {
          Future<void> pickImage() async {
            final picker = ImagePicker();
            final picked = await picker.pickImage(source: ImageSource.gallery, imageQuality: 80);
            if (picked != null) {
              final bytes = await picked.readAsBytes();
              setDialogState(() {
                evidenceImage = picked;
                evidenceImageBytes = bytes;
              });
              // Immediately fetch GPS
              try {
                final locData = await LocationService().getCurrentLocation(doReverseGeocode: false);
                setDialogState(() {
                  resolutionLocation = locData;
                  resolutionTimestamp = locData.timestamp;
                });
              } catch (_) {
                // If location fails, we just don't have it.
              }
            }
          }

          return AlertDialog(
            title: Text('Change status: #${issue.id}'),
            content: SizedBox(
              width: 520,
              child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  DropdownButtonFormField<String>(
                    value: selectedStatus,
                    decoration: InputDecoration(
                      labelText: 'New status (current: ${humanizeStatus(issue.status)})',
                      border: const OutlineInputBorder(),
                    ),
                    items: [
                      for (final st in nextStatuses)
                        DropdownMenuItem(value: st, child: Text(st == 'PENDING' ? 'Reopen (Pending)' : humanizeStatus(st))),
                    ],
                    onChanged: (val) {
                      if (val != null) setDialogState(() => selectedStatus = val);
                    },
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: commentCtrl,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      labelText: 'Official Remark / Notes',
                      hintText: 'Action taken or reason...',
                    ),
                  ),
                  if (selectedStatus == 'RESOLVED') ...[
                    const SizedBox(height: 16),
                    const Text('Resolution evidence', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                    const Text('Notes (min 5 characters) are required. A photo is optional; the browser location, if allowed, is compared with the issue location.',
                        style: TextStyle(fontSize: 11.5, color: AppColors.textSecondary)),
                    const SizedBox(height: 8),
                    if (evidenceImage != null)
                      Stack(
                        alignment: Alignment.topRight,
                        children: [
                          ClipRRect(
                            borderRadius: BorderRadius.circular(8),
                            child: Image.memory(evidenceImageBytes!, height: 120, width: double.infinity, fit: BoxFit.cover),
                          ),
                          IconButton(
                            icon: const Icon(Icons.close, color: Colors.white),
                            onPressed: () => setDialogState(() {
                              evidenceImage = null;
                              evidenceImageBytes = null;
                            }),
                          ),
                        ],
                      )
                    else
                      OutlinedButton.icon(
                        onPressed: pickImage,
                        icon: const Icon(Icons.camera_alt),
                        label: const Text('Upload resolution photo'),
                        style: OutlinedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                        ),
                      ),
                  ]
                ],
              ),
            ),
            ),
            actions: [
              TextButton(
                onPressed: isSubmitting ? null : () => Navigator.pop(ctx),
                child: const Text('Cancel'),
              ),
              ElevatedButton(
                style: ElevatedButton.styleFrom(backgroundColor: AppColors.primary, foregroundColor: Colors.white),
                onPressed: isSubmitting
                    ? null
                    : () async {
                        final comment = commentCtrl.text.trim();
                        if (selectedStatus == 'RESOLVED' && comment.length < 5) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('Please provide detailed resolution notes (min 5 chars).')),
                          );
                          return;
                        }

                        setDialogState(() => isSubmitting = true);
                        try {
                          if (selectedStatus == 'RESOLVED') {
                            await _civicIssueService.resolveCivicIssue(
                              issue.id,
                              comment,
                              imageBytes: evidenceImageBytes,
                              imageName: evidenceImage?.name,
                              latitude: resolutionLocation?.latitude,
                              longitude: resolutionLocation?.longitude,
                              timestamp: resolutionTimestamp,
                            );
                          } else {
                            await _civicIssueService.updateStatus(
                              issue.id,
                              status: selectedStatus,
                              comment: comment.isNotEmpty ? comment : null,
                            );
                          }
                          if (mounted) {
                            Navigator.pop(ctx);
                            await _loadDashboard();
                            if (mounted) {
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(content: Text(selectedStatus == 'RESOLVED' ? 'Issue resolved and saved.' : 'Issue status updated.')),
                              );
                            }
                          }
                        } catch (e) {
                          setDialogState(() => isSubmitting = false);
                          if (mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(content: Text('Failed: $e'), backgroundColor: Colors.red),
                            );
                          }
                        }
                      },
                child: isSubmitting
                    ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                    : const Text('Update'),
              ),
            ],
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        title: const Text('Municipal dashboard'),
        actions: [
          if (user != null)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: Center(
                child: Text('${user.fullName} · ${user.role}',
                    style: const TextStyle(fontSize: 13, color: AppColors.textSecondary)),
              ),
            ),
          IconButton(icon: const Icon(Icons.refresh), tooltip: 'Refresh', onPressed: _loadDashboard),
          TextButton.icon(
            onPressed: () => context.push('/transparency'),
            icon: const Icon(Icons.insights_outlined),
            label: const Text('Transparency'),
          ),
          TextButton.icon(
            onPressed: () => context.push('/home'),
            icon: const Icon(Icons.home_outlined),
            label: const Text('Citizen view'),
          ),
          IconButton(
            icon: const Icon(Icons.logout),
            tooltip: 'Logout',
            onPressed: () async {
              await ref.read(authProvider.notifier).logout();
              if (mounted) context.go('/login');
            },
          ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _loadError != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.cloud_off, size: 40, color: AppColors.textSecondary),
                        const SizedBox(height: 12),
                        Text('Could not load civic issues.\n$_loadError', textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton(onPressed: _loadDashboard, child: const Text('Retry')),
                      ],
                    ),
                  ),
                )
              : RefreshIndicator(
                  onRefresh: _loadDashboard,
                  child: SingleChildScrollView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(16),
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 1200),
                        child: _buildContent(),
                      ),
                    ),
                  ),
                ),
    );
  }

  Widget _buildContent() {
    final issues = _issues;
    final categories = _allIssues.map((i) => i.category).toSet().toList()..sort();
    final localities = _allIssues.map((i) => i.locality).whereType<String>().toSet().toList()..sort();
    final hasDemo = _allIssues.any((i) => i.isSynthetic);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Text('Civic issues in your jurisdiction',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: AppColors.textPrimary)),
        const SizedBox(height: 4),
        const Text(
          'Each civic issue groups one or more citizen reports of the same problem. Assign a department, record progress and attach resolution evidence.',
          style: TextStyle(color: AppColors.textSecondary),
        ),
        if (hasDemo) ...[
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: Colors.orange.shade50, borderRadius: BorderRadius.circular(8)),
            child: Text(
              'This list contains fictional demonstration records (marked "Demo data"). They are not real municipal complaints.',
              style: TextStyle(color: Colors.deepOrange.shade900, fontSize: 12.5),
            ),
          ),
        ],
        const SizedBox(height: 16),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            _kpi('All issues', _allIssues.length, null, AppColors.primary),
            _kpi('Pending', _countStatus('PENDING'), 'PENDING', AppColors.getStatusColor('PENDING')),
            _kpi('Assigned', _countStatus('ASSIGNED'), 'ASSIGNED', AppColors.getStatusColor('ASSIGNED')),
            _kpi('In progress', _countStatus('IN_PROGRESS'), 'IN_PROGRESS', AppColors.getStatusColor('IN_PROGRESS')),
            _kpi('Resolved', _countStatus('RESOLVED'), 'RESOLVED', AppColors.getStatusColor('RESOLVED')),
            _kpi('Closed', _countStatus('CLOSED'), 'CLOSED', AppColors.getStatusColor('CLOSED')),
          ],
        ),
        const SizedBox(height: 16),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 300,
              child: TextField(
                decoration: const InputDecoration(
                  prefixIcon: Icon(Icons.search),
                  hintText: 'Search title, address, #id, department',
                  isDense: true,
                  border: OutlineInputBorder(),
                ),
                controller: _searchController,
                onChanged: (v) => setState(() => _search = v),
              ),
            ),
            _dropdown<String?>('Category', _categoryFilter, [null, ...categories],
                (v) => v ?? 'All categories', (v) => setState(() => _categoryFilter = v)),
            _dropdown<String?>('Locality', _localityFilter, [null, ...localities],
                (v) => v ?? 'All localities', (v) => setState(() => _localityFilter = v)),
            _dropdown<String>('Sort', _sort, const ['newest', 'oldest', 'severity', 'reports'],
                (v) => const {
                      'newest': 'Newest first',
                      'oldest': 'Oldest first',
                      'severity': 'Highest severity',
                      'reports': 'Most citizen reports',
                    }[v]!,
                (v) => setState(() => _sort = v ?? 'newest')),
          ],
        ),
        const SizedBox(height: 14),
        Text('${issues.length} issue${issues.length == 1 ? '' : 's'} shown',
            style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.textSecondary)),
        const SizedBox(height: 10),
        if (issues.isEmpty)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 40),
            child: Center(child: Text('No issues match the current filters.')),
          )
        else
          for (final i in issues) ...[
            _issueCard(i),
            const SizedBox(height: 12),
          ],
      ],
    );
  }

  Widget _kpi(String label, int value, String? status, Color color) {
    final selected = _statusFilter == status;
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: () => setState(() => _statusFilter = status),
      child: Container(
        width: 150,
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: selected ? color.withOpacity(0.12) : Colors.white,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: selected ? color : Colors.grey.shade300, width: selected ? 2 : 1),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('$value', style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: color)),
            Text(label, style: const TextStyle(fontSize: 12.5, color: AppColors.textSecondary)),
          ],
        ),
      ),
    );
  }

  Widget _dropdown<T>(String label, T value, List<T> options, String Function(T) text, ValueChanged<T?> onChanged) {
    return SizedBox(
      width: 210,
      child: DropdownButtonFormField<T>(
        value: value,
        isExpanded: true,
        decoration: InputDecoration(labelText: label, isDense: true, border: const OutlineInputBorder()),
        items: [for (final o in options) DropdownMenuItem<T>(value: o, child: Text(text(o), overflow: TextOverflow.ellipsis))],
        onChanged: onChanged,
      ),
    );
  }

  Widget _chip(String text, Color bg, Color fg, {IconData? icon}) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(6)),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[Icon(icon, size: 13, color: fg), const SizedBox(width: 4)],
            Text(text, style: TextStyle(fontSize: 11.5, color: fg, fontWeight: FontWeight.w600)),
          ],
        ),
      );

  Widget _issueCard(CivicIssueModel i) {
    final statusColor = AppColors.getStatusColor(i.status);
    final canChange = (_transitions[i.status] ?? const []).isNotEmpty;
    final ageDays = DateTime.now().difference(i.createdAt).inDays;
    final severityColor = switch (i.severity) {
      'CRITICAL' => Colors.red.shade700,
      'HIGH' => Colors.orange.shade800,
      'LOW' => Colors.green.shade700,
      _ => Colors.amber.shade800,
    };
    return Card(
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text('#${i.id}', style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.textSecondary)),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    presentComplaintTitle(i.title, isSynthetic: i.isSynthetic),
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                _chip(humanizeStatus(i.status), statusColor.withOpacity(0.15), statusColor),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              presentComplaintDescription(i.description, isSynthetic: i.isSynthetic),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontSize: 13, color: AppColors.textSecondary),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                _chip(i.category, AppColors.primary.withOpacity(0.1), AppColors.primary),
                _chip('Severity: ${i.severity[0]}${i.severity.substring(1).toLowerCase()}',
                    severityColor.withOpacity(0.12), severityColor),
                _chip('${i.reportCount} citizen report${i.reportCount == 1 ? '' : 's'}',
                    i.reportCount > 1 ? Colors.purple.shade50 : Colors.grey.shade100,
                    i.reportCount > 1 ? Colors.purple.shade800 : Colors.grey.shade700,
                    icon: Icons.groups_outlined),
                if (i.locality != null)
                  _chip(i.locality!, Colors.grey.shade100, Colors.grey.shade800, icon: Icons.place_outlined),
                _chip(ageDays == 0 ? 'Opened today' : 'Opened $ageDays day${ageDays == 1 ? '' : 's'} ago',
                    Colors.grey.shade100, Colors.grey.shade800, icon: Icons.schedule),
                _chip(
                    i.assignedDepartmentId != null && i.assignedDepartmentId!.isNotEmpty
                        ? presentDepartment(i.assignedDepartmentId!, isSynthetic: i.isSynthetic)
                        : 'No department yet',
                    Colors.teal.shade50,
                    Colors.teal.shade900,
                    icon: Icons.account_tree_outlined),
                if (i.aiCategory != null)
                  _chip(
                      'AI: ${i.aiCategory}${i.aiConfidence != null ? ' (${(i.aiConfidence! * 100).toStringAsFixed(0)}%)' : ''}',
                      Colors.blue.shade50,
                      Colors.blue.shade800,
                      icon: Icons.auto_awesome),
                if (i.isSynthetic) _chip('Demo data', Colors.orange.shade50, Colors.deepOrange.shade800),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                FilledButton.tonal(
                  onPressed: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(builder: (context) => CivicIssueDetailScreen(issueId: i.id)),
                    ).then((_) => _loadDashboard());
                  },
                  child: const Text('Open issue'),
                ),
                if (i.status != 'CLOSED')
                  OutlinedButton.icon(
                    onPressed: () => _assignDepartment(i),
                    icon: const Icon(Icons.account_tree_outlined, size: 18),
                    label: Text(i.assignedDepartmentId == null ? 'Assign department' : 'Reassign'),
                  ),
                if (canChange)
                  FilledButton(
                    onPressed: () => _showStatusDialog(i),
                    child: const Text('Update status'),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
