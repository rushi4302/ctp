import 'dart:typed_data';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:image_picker/image_picker.dart';
import '../../../core/constants/app_colors.dart';
import '../../../core/services/location_service.dart';
import '../../../core/services/report_service.dart';
import '../../feed/providers/report_provider.dart';
import 'civic_camera_screen.dart';

class CreateReportScreen extends ConsumerStatefulWidget {
  final bool autoLaunchCamera;
  const CreateReportScreen({super.key, this.autoLaunchCamera = false});

  @override
  ConsumerState<CreateReportScreen> createState() => _CreateReportScreenState();
}

class _CreateReportScreenState extends ConsumerState<CreateReportScreen> {
  final _formKey = GlobalKey<FormState>();
  final _descriptionController = TextEditingController();
  final _reportService = ReportService();
  final _locationService = LocationService();

  XFile? _capturedFile;
  Uint8List? _capturedImageBytes;
  DateTime? _captureTimestamp;
  CivicLocationData? _civicLocation;

  String? _locationError;

  bool _isSubmitting = false;
  bool _isResolvingLocation = false;
  bool _isSelectingPhoto = false;
  bool _isAnalyzing = false;
  bool _trainingDataConsent = false;
  String? _selectedCategory;
  String _severity = 'MEDIUM';
  String? _selectedLocality;
  /// Where the coordinates came from: 'camera', 'device' or 'manual'.
  String _locationSource = 'camera';
  bool _photoFromCamera = true;

  static const _knownLocalities = [
    'Wagholi', 'Kharadi', 'Viman Nagar', 'Lohegaon', 'Dhanori', 'Kothrud',
    'Hadapsar', 'Yerawada', 'Kalyani Nagar', 'Hinjewadi', 'Baner', 'Aundh',
  ];
  Map<String, dynamic>? _aiAnalysis;
  AIAnalysisFailure? _aiAnalysisFailure;

  @override
  void initState() {
    super.initState();
    if (widget.autoLaunchCamera) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _openCamera();
      });
    }
  }

  @override
  void dispose() {
    _descriptionController.dispose();
    super.dispose();
  }

  /// Opens the In-App Camera screen with live preview, instant capture timestamp,
  /// GPS acquisition, reverse geocoding, and Citizen Confirmation.
  Future<void> _openCamera() async {
    try {
      final result = await Navigator.of(context).push<CivicCaptureResult>(
        MaterialPageRoute(builder: (context) => const CivicCameraScreen()),
      );

      if (result != null && mounted) {
        setState(() {
          _capturedFile = result.file;
          _capturedImageBytes = result.bytes;
          _captureTimestamp = result.captureTimestamp;
          _civicLocation = result.location;
          _locationSource = 'camera';
          _photoFromCamera = true;
          _locationError = null;
          _aiAnalysis = null;
          _aiAnalysisFailure = null;
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Could not launch camera: $e'),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _editLocation() async {
    final current = _civicLocation;
    final latitude = TextEditingController(
      text: current?.latitude.toStringAsFixed(6) ?? '',
    );
    final longitude = TextEditingController(
      text: current?.longitude.toStringAsFixed(6) ?? '',
    );
    final values = await showDialog<(double, double)>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Review report location'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text(
              'Adjust the coordinates if the photo location is inaccurate.',
            ),
            const SizedBox(height: 16),
            TextField(
              controller: latitude,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
                signed: true,
              ),
              decoration: const InputDecoration(labelText: 'Latitude'),
            ),
            TextField(
              controller: longitude,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
                signed: true,
              ),
              decoration: const InputDecoration(labelText: 'Longitude'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              final lat = double.tryParse(latitude.text.trim());
              final lon = double.tryParse(longitude.text.trim());
              if (lat == null ||
                  lon == null ||
                  lat < -90 ||
                  lat > 90 ||
                  lon < -180 ||
                  lon > 180) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content: Text('Enter valid latitude and longitude.'),
                  ),
                );
                return;
              }
              Navigator.pop(dialogContext, (lat, lon));
            },
            child: const Text('Use location'),
          ),
        ],
      ),
    );
    latitude.dispose();
    longitude.dispose();
    if (values == null || !mounted) return;
    await _applyCoordinates(values.$1, values.$2);
  }

  /// Map picker: click/tap to drop the pin on the issue location.
  Future<void> _pickOnMap() async {
    final current = _civicLocation;
    var locationConfirmedByCitizen = current != null;
    LatLng selected = current != null
        ? LatLng(current.latitude, current.longitude)
        : const LatLng(18.5808, 73.9787); // Wagholi, Pune (default view)
    final picked = await showDialog<LatLng>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setDialogState) => Dialog(
          insetPadding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 900, maxHeight: 640),
            child: Column(
              children: [
                const ListTile(
                  leading: Icon(Icons.place_outlined, color: AppColors.primary),
                  title: Text('Pick the issue location'),
                  subtitle: Text('Tap the map to choose the issue location. Map data © OpenStreetMap contributors.'),
                ),
                Expanded(
                  child: FlutterMap(
                    options: MapOptions(
                      initialCenter: selected,
                      initialZoom: 16,
                      onTap: (_, point) => setDialogState(() {
                        selected = point;
                        locationConfirmedByCitizen = true;
                      }),
                    ),
                    children: [
                      TileLayer(
                        urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                        userAgentPackageName: 'com.example.frontend',
                      ),
                      MarkerLayer(markers: [
                        Marker(
                          point: selected,
                          width: 44,
                          height: 44,
                          alignment: Alignment.topCenter,
                          child: const Icon(Icons.location_on, color: Colors.red, size: 42),
                        ),
                      ]),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          locationConfirmedByCitizen
                              ? '${selected.latitude.toStringAsFixed(6)}, ${selected.longitude.toStringAsFixed(6)}'
                              : 'Tap the map to choose a location',
                          style: const TextStyle(fontFamily: 'monospace'),
                        ),
                      ),
                      TextButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('Cancel')),
                      const SizedBox(width: 8),
                      FilledButton.icon(
                        onPressed: locationConfirmedByCitizen
                            ? () => Navigator.pop(dialogContext, selected)
                            : null,
                        icon: const Icon(Icons.check),
                        label: const Text('Use this location'),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
    if (picked == null || !mounted) return;
    await _applyCoordinates(picked.latitude, picked.longitude);
  }

  Future<void> _applyCoordinates(double lat, double lon) async {
    final current = _civicLocation;
    final values = (lat, lon);
    setState(() => _isResolvingLocation = true);
    try {
      final resolved = await _locationService.reverseGeocode(
        values.$1,
        values.$2,
        accuracy: current?.accuracy ?? 0,
        timestamp: current?.timestamp ?? DateTime.now(),
      );
      if (!mounted) return;
      setState(() {
        _civicLocation = resolved;
        _locationSource = 'manual';
        _locationError = null;
        _isResolvingLocation = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _civicLocation =
            current?.copyWith(
              latitude: values.$1,
              longitude: values.$2,
              address:
                  '${values.$1.toStringAsFixed(6)}, ${values.$2.toStringAsFixed(6)}',
            ) ??
            CivicLocationData(
              latitude: values.$1,
              longitude: values.$2,
              accuracy: 0,
              timestamp: DateTime.now(),
              address:
                  '${values.$1.toStringAsFixed(6)}, ${values.$2.toStringAsFixed(6)}',
            );
        _locationSource = 'manual';
        _locationError =
            'Address lookup unavailable; the selected coordinates were kept.';
        _isResolvingLocation = false;
      });
    }
  }

  Future<void> _useCurrentLocation() async {
    if (_isResolvingLocation) return;
    setState(() {
      _isResolvingLocation = true;
      _locationError = null;
    });
    try {
      final location = await _locationService.getCurrentLocation();
      if (!mounted) return;
      setState(() {
        _civicLocation = location;
        _locationSource = 'device';
        _locationError = null;
      });
    } on LocationException catch (error) {
      if (!mounted) return;
      setState(() => _locationError = error.message);
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _locationError =
            'Could not get the current location. Check location permission or choose the location manually on the map.';
      });
    } finally {
      if (mounted) setState(() => _isResolvingLocation = false);
    }
  }

  Future<void> _pickFromGallery() async {
    try {
      final image = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        imageQuality: 85,
      );
      if (image == null || !mounted) return;
      setState(() => _isSelectingPhoto = true);
      final bytes = await image.readAsBytes();
      DateTime capturedAt;
      try {
        capturedAt = await image.lastModified();
      } catch (_) {
        capturedAt = DateTime.now();
      }
      // Preserve a pin the citizen already chose. On web, acquire GPS from the
      // explicit button so the browser permission prompt follows a user gesture.
      final manuallySelectedLocation =
          _locationSource == 'manual' ? _civicLocation : null;
      CivicLocationData? location = manuallySelectedLocation;
      String? locationError;
      if (manuallySelectedLocation == null && !kIsWeb) {
        try {
          location = await _locationService.getCurrentLocation();
        } catch (error) {
          locationError = error is LocationException
              ? error.message
              : 'Location unavailable. Set the issue coordinates before submitting.';
        }
      } else if (location == null) {
        locationError =
            'Use your current location or choose a location on the map before submitting.';
      }
      if (!mounted) return;
      setState(() {
        _capturedFile = image;
        _capturedImageBytes = bytes;
        _captureTimestamp = capturedAt;
        _civicLocation = location;
        if (location != null && manuallySelectedLocation == null) {
          _locationSource = 'device';
        }
        _photoFromCamera = false;
        _locationError = locationError;
        _isSelectingPhoto = false;
        _aiAnalysis = null;
        _aiAnalysisFailure = null;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() => _isSelectingPhoto = false);
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Could not select photo: $error')));
    }
  }

  Future<void> _analyzeWithAI() async {
    final image = _capturedImageBytes;
    if (image == null) return;
    setState(() => _isAnalyzing = true);
    try {
      final result = await _reportService.analyzeAI(
        text: _descriptionController.text.trim(),
        imageBytes: image,
      );
      if (!mounted) return;
      setState(() {
        _aiAnalysis = result;
        _aiAnalysisFailure = null;
        _isAnalyzing = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _aiAnalysis = null;
        _aiAnalysisFailure = error is AIAnalysisFailure
            ? error
            : const AIAnalysisFailure(
                AIAnalysisFailureKind.api,
                'AI analysis failed. Please try again.',
              );
        _isAnalyzing = false;
      });
    }
  }

  /// Submits the civic report with photo, captured timestamp, and structured location metadata.
  Future<void> _submitReport() async {
    // 1. Photo validation
    if (_capturedImageBytes == null || _captureTimestamp == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Please capture a photo of the civic issue before submitting.',
          ),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    // 2. Location validation
    if (_civicLocation == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            _locationError ??
                'Location required. Please wait for GPS or retake photo.',
          ),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    // 3. Description validation
    if (!_formKey.currentState!.validate()) return;

    setState(() => _isSubmitting = true);

    try {
      final description = _descriptionController.text.trim();
      final autoTitle = description.length > 60
          ? '${description.substring(0, 57)}...'
          : description;

      final report = await _reportService.createReport(
        title: autoTitle,
        description: description,
        latitude: _civicLocation!.latitude,
        longitude: _civicLocation!.longitude,
        category: _selectedCategory,
        severity: _severity,
        locationAccuracy: _locationSource == 'manual' ? null : _civicLocation!.accuracy,
        captureTimestamp: _captureTimestamp,
        address: _civicLocation!.displayAddress,
        locality: _selectedLocality ?? _civicLocation!.locality ?? _civicLocation!.subLocality,
        city: _civicLocation!.city,
        district: _civicLocation!.district,
        state: _civicLocation!.state,
        postalCode: _civicLocation!.postalCode,
        imageBytes: _capturedImageBytes,
        imageName: _capturedFile?.name ?? 'captured_issue.jpg',
        trainingDataConsent: _trainingDataConsent,
      );

      // Refresh global feed
      ref.read(reportListProvider.notifier).fetchReports();

      if (mounted) {
        setState(() => _isSubmitting = false);
        await _showSubmissionResult(report);
        if (mounted) context.pushReplacement('/reports/${report.id}');
      }
    } catch (e) {
      if (mounted) {
        setState(() => _isSubmitting = false);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Submission failed: $e'),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _showSubmissionResult(dynamic report) async {
    final detection = (report.duplicateDetection as Map<String, dynamic>?) ?? const {};
    final linked = detection['linked_to_existing_issue'] == true;
    final count = detection['report_count'] ?? report.relatedReportCount;
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        icon: Icon(linked ? Icons.groups_2_outlined : Icons.check_circle_outline,
            color: linked ? Colors.deepPurple : Colors.green, size: 40),
        title: Text(linked ? 'Linked to an existing civic issue' : 'Complaint submitted'),
        content: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Your complaint ID is #${report.id}.', style: const TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              Text(linked
                  ? 'Other citizens have already reported this problem. Your report is kept and linked to civic issue #${report.civicIssueId}, which now has $count citizen reports, so the municipality handles it as one work item.'
                  : 'A new civic issue #${report.civicIssueId} was created and sent for municipal review.'),
              if ((detection['explanation'] as String?)?.isNotEmpty == true) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: AppColors.background,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: AppColors.border),
                  ),
                  child: Text('Why: ${detection['explanation']}',
                      style: const TextStyle(fontSize: 12, color: AppColors.textSecondary)),
                ),
              ],
              const SizedBox(height: 8),
              const Text('Duplicate matching uses category, distance, wording similarity and photo similarity. '
                  'Officers can still review the link.',
                  style: TextStyle(fontSize: 11, color: AppColors.textSecondary)),
            ],
          ),
        ),
        actions: [
          FilledButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('Track my complaint')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(title: const Text('Report Civic Issue')),
      body: Align(
       alignment: Alignment.topCenter,
       child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 860),
        child: SingleChildScrollView(
        padding: const EdgeInsets.all(20.0),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 1. Camera Section (Prompt or Photo Preview)
              _buildCameraSection(),
              const SizedBox(height: 16),

              // 2. Structured Verification Details Card (When photo is captured)
              if (_captureTimestamp != null) ...[
                if (_civicLocation != null) _buildVerificationCard(),
                if (_civicLocation == null)
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.orange.shade50,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: Colors.orange.shade200),
                    ),
                    child: Text(
                      _locationError ?? 'Set the issue location before submitting.',
                      style: TextStyle(color: Colors.orange.shade900),
                    ),
                  ),
                Wrap(
                  alignment: WrapAlignment.end,
                  spacing: 8,
                  children: [
                  FilledButton.icon(
                    key: const ValueKey('use-current-location'),
                    onPressed: _isResolvingLocation ? null : _useCurrentLocation,
                    icon: _isResolvingLocation
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.my_location),
                    label: Text(_isResolvingLocation
                        ? 'Getting current location…'
                        : 'Use my current location'),
                  ),
                  FilledButton.tonalIcon(
                    onPressed: _isResolvingLocation ? null : _pickOnMap,
                    icon: const Icon(Icons.map_outlined),
                    label: Text(_civicLocation == null ? 'Pick location on map' : 'Adjust pin on map'),
                  ),
                  TextButton.icon(
                    onPressed: _isResolvingLocation ? null : _editLocation,
                    icon: _isResolvingLocation
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.edit_location_alt_outlined),
                    label: Text(
                      _isResolvingLocation
                          ? 'Resolving location…'
                          : _civicLocation == null
                          ? 'Enter coordinates'
                          : 'Edit coordinates',
                    ),
                  ),
                  ],
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String?>(
                  value: _selectedLocality,
                  decoration: InputDecoration(
                    labelText: 'Locality',
                    helperText: _civicLocation?.locality != null
                        ? 'Detected from the map: ${_civicLocation!.locality}'
                        : 'Used for locality statistics on the transparency dashboard',
                    border: const OutlineInputBorder(),
                  ),
                  items: [
                    const DropdownMenuItem<String?>(value: null, child: Text('Use detected locality')),
                    ..._knownLocalities.map((name) => DropdownMenuItem<String?>(value: name, child: Text(name))),
                  ],
                  onChanged: (value) => setState(() => _selectedLocality = value),
                ),
                const SizedBox(height: 20),
              ],

              // 3. Description Field
              _buildDescriptionField(),
              const SizedBox(height: 16),
              DropdownButtonFormField<String?>(
                value: _selectedCategory,
                decoration: const InputDecoration(
                  labelText: 'Issue category',
                  border: OutlineInputBorder(),
                ),
                items: const [
                  DropdownMenuItem<String?>(
                    value: null,
                    child: Text('Use AI suggestion when available'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Pothole/Road Damage',
                    child: Text('Pothole / road damage'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Garbage',
                    child: Text('Garbage'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Flooding / Waterlogging',
                    child: Text('Flooding / waterlogging'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Water Leakage',
                    child: Text('Water leakage'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Streetlight Issue',
                    child: Text('Streetlight issue'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Drainage Problem',
                    child: Text('Drainage problem'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Traffic Issue',
                    child: Text('Traffic issue'),
                  ),
                  DropdownMenuItem<String?>(
                    value: 'Other',
                    child: Text('Other'),
                  ),
                ],
                onChanged: (value) => setState(() => _selectedCategory = value),
              ),
              const SizedBox(height: 12),
              DropdownButtonFormField<String>(
                value: _severity,
                decoration: const InputDecoration(
                  labelText: 'How serious is it?',
                  helperText: 'Officers can adjust severity after review',
                  border: OutlineInputBorder(),
                ),
                items: const [
                  DropdownMenuItem(value: 'LOW', child: Text('Low – inconvenience')),
                  DropdownMenuItem(value: 'MEDIUM', child: Text('Medium – needs attention')),
                  DropdownMenuItem(value: 'HIGH', child: Text('High – safety risk')),
                  DropdownMenuItem(value: 'CRITICAL', child: Text('Critical – immediate danger')),
                ],
                onChanged: (value) => setState(() => _severity = value ?? 'MEDIUM'),
              ),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: _capturedImageBytes == null || _isAnalyzing
                    ? null
                    : _analyzeWithAI,
                icon: _isAnalyzing
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.auto_awesome_outlined),
                label: Text(
                  _isAnalyzing ? 'Analyzing image…' : 'Analyze photo with AI',
                ),
              ),
              if (_aiAnalysis != null) _buildAiResult(_aiAnalysis!),
              if (_aiAnalysisFailure != null)
                _buildAiFailure(_aiAnalysisFailure!),
              const SizedBox(height: 16),

              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                value: _trainingDataConsent,
                onChanged: (value) =>
                    setState(() => _trainingDataConsent = value ?? false),
                controlAffinity: ListTileControlAffinity.leading,
                title: const Text(
                  'Optional: allow de-identified use for AI improvement',
                ),
                subtitle: const Text(
                  'If you agree, report text and AI predictions may be included in an admin-only export. '
                  'Photos are not included in this export. '
                  'Examples remain unverified and must be reviewed and labelled before training. '
                  'Your choice does not affect complaint handling.',
                ),
              ),
              const SizedBox(height: 12),

              // 4. Submit Button
              _buildSubmitButton(),
            ],
          ),
        ),
      ),
       ),
      ),
    );
  }

  /// Builds either the photo preview or the prominent In-App Camera launch card.
  Widget _buildCameraSection() {
    if (_capturedImageBytes != null) {
      return Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(14),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.08),
              blurRadius: 10,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: Stack(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(14),
              child: Image.memory(
                _capturedImageBytes!,
                width: double.infinity,
                height: 240,
                fit: BoxFit.cover,
              ),
            ),
            Positioned(
              top: 10,
              right: 10,
              child: ElevatedButton.icon(
                onPressed: _openCamera,
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.black.withOpacity(0.75),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 8,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(20),
                  ),
                ),
                icon: const Icon(Icons.camera_alt, size: 16),
                label: const Text(
                  'Retake Photo',
                  style: TextStyle(fontSize: 13, fontWeight: FontWeight.bold),
                ),
              ),
            ),
          ],
        ),
      );
    }

    return InkWell(
      onTap: _openCamera,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        height: 200,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppColors.border, width: 1.5),
        ),
        child: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: AppColors.primary.withOpacity(0.1),
                  shape: BoxShape.circle,
                ),
                child: const Icon(
                  Icons.camera_alt_outlined,
                  size: 44,
                  color: AppColors.primary,
                ),
              ),
              const SizedBox(height: 12),
              const Text(
                'Capture Photo of Issue',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 4),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                onPressed: _isSelectingPhoto ? null : _pickFromGallery,
                icon: _isSelectingPhoto
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.photo_library_outlined),
                label: const Text('Choose from gallery'),
              ),
            ],
          ),
        ),
      ),
    );
  }

  /// Displays structured metadata captured at the exact moment of photo creation.
  Widget _buildVerificationCard() {
    final formattedTime = DateFormat(
      'd MMM yyyy, hh:mm a',
    ).format(_captureTimestamp!);
    final landmark = _civicLocation?.landmark;
    final area = _civicLocation?.displayArea;
    final city = _civicLocation?.displayCity;
    final coords = _civicLocation?.coordinatesFormatted;
    final accuracy = _civicLocation?.accuracyFormatted;

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Colors.teal.shade200),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.04),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(_locationSource == 'camera' ? Icons.verified : Icons.place_outlined, color: Colors.teal, size: 20),
              const SizedBox(width: 8),
              Text(
                switch (_locationSource) {
                  'camera' => 'Geotag & timestamp recorded by in-app camera',
                  'device' => 'Location from this device at upload time',
                  _ => 'Location set manually on the map',
                },
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 14,
                  color: AppColors.textPrimary,
                ),
              ),
              const Spacer(),
              if (_locationSource != 'manual')
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: Colors.teal.shade50,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.teal.shade200),
                ),
                child: Text(
                  '±$accuracy',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.bold,
                    color: Colors.teal.shade800,
                  ),
                ),
              ),
            ],
          ),
          const Divider(height: 18),

          // Captured Time
          _buildInfoRow(
            icon: Icons.access_time_filled,
            iconColor: Colors.deepPurple,
            label: _photoFromCamera ? '🕒 Captured' : '🕒 Photo file date',
            value: formattedTime,
          ),
          const SizedBox(height: 8),

          // Landmark / Building (if available)
          if (landmark != null && landmark.isNotEmpty) ...[
            _buildInfoRow(
              icon: Icons.apartment,
              iconColor: AppColors.primary,
              label: '📍 Location',
              value: landmark,
            ),
            const SizedBox(height: 8),
          ],

          // Area
          _buildInfoRow(
            icon: Icons.holiday_village_outlined,
            iconColor: Colors.orange.shade800,
            label: area != null && area.toLowerCase() == city?.toLowerCase()
                ? '🏘️ Area / City'
                : '🏘️ Area',
            value: area ?? 'Area not detected',
          ),
          const SizedBox(height: 8),
          if (city != null &&
              (area == null || area.toLowerCase() != city.toLowerCase())) ...[
            _buildInfoRow(
              icon: Icons.location_city,
              iconColor: Colors.teal,
              label: '🏙️ City',
              value: city,
            ),
            const SizedBox(height: 8),
          ],

          // Coordinates
          _buildInfoRow(
            icon: Icons.my_location,
            iconColor: Colors.blueGrey,
            label: '🌐 Coordinates',
            value: coords ?? 'Unknown',
          ),
        ],
      ),
    );
  }

  Widget _buildInfoRow({
    required IconData icon,
    required Color iconColor,
    required String label,
    required String value,
  }) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 105,
          child: Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: Colors.grey.shade600,
            ),
          ),
        ),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.bold,
              color: AppColors.textPrimary,
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildDescriptionField() {
    return TextFormField(
      controller: _descriptionController,
      minLines: 4,
      maxLines: 7,
      decoration: InputDecoration(
        labelText: 'Description *',
        hintText: 'Describe the civic issue in detail...',
        alignLabelWithHint: true,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
        filled: true,
        fillColor: Colors.white,
      ),
      validator: (val) {
        if (val == null || val.trim().length < 5) {
          return 'Please provide a description (min 5 characters)';
        }
        return null;
      },
    );
  }

  Widget _buildAiResult(Map<String, dynamic> result) {
    final category =
        (result['suggested_category'] ?? result['recommended_category'])
            as String?;
    final confidence = (result['suggested_confidence'] as num?)?.toDouble();
    final confidenceCalibrated = result['confidence_calibrated'] == true;
    final processingTimeMs = (result['processing_time_ms'] as num?)?.toDouble();
    final rawAvailability = result['available_models'];
    final Map<String, String> availability;
    if (rawAvailability is Map) {
      availability = rawAvailability.map(
        (key, value) => MapEntry(key.toString(), value.toString()),
      );
    } else {
      // Keep the client readable against the previous API response shape
      // during a rolling web/API deployment.
      availability = {};
      const legacyAnalysisKeys = {
        'nlp': 'text_analysis',
        'tflite': 'image_analysis',
        'yolo': 'object_detection_analysis',
      };
      for (final entry in legacyAnalysisKeys.entries) {
        final analysis = result[entry.value];
        if (analysis is Map) {
          availability[entry.key] =
              analysis['status']?.toString() ??
              (analysis['available'] == true ? 'available' : 'unavailable');
        }
      }
    }
    final requestedStatuses = availability.entries
        .where((entry) => entry.value != 'not_requested')
        .toList();
    final availableCount = requestedStatuses
        .where((entry) => entry.value == 'available')
        .length;
    final unavailable = requestedStatuses
        .where((entry) => entry.value == 'unavailable')
        .map(
          (entry) => switch (entry.key) {
            'nlp' => 'Text classifier',
            'tflite' => 'Image classifier',
            'yolo' => 'Object detector',
            _ => 'AI check',
          },
        )
        .toList();
    final detectionResult = result['object_detection_analysis'];
    final detections =
        detectionResult is Map && detectionResult['available'] == true
        ? (detectionResult['detections'] as List? ?? const [])
        : const [];
    final heading = category != null
        ? unavailable.isEmpty
              ? 'AI prediction: $category'
              : 'Partial AI analysis: $category'
        : availableCount == 0
        ? 'AI models unavailable'
        : 'Analysis completed without a supported category prediction';
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(heading, style: const TextStyle(fontWeight: FontWeight.bold)),
            if (processingTimeMs != null && availableCount > 0)
              Text(
                'Server-side analysis: ${processingTimeMs.toStringAsFixed(1)} ms. This excludes network delay.',
              ),
            if (unavailable.isNotEmpty)
              Text(
                'Unavailable checks: ${unavailable.join(', ')}. Review the complaint and selected category manually.',
              ),
            if (availableCount == 0)
              const Text(
                'The requested AI checks are unavailable. You can still submit the complaint; your selected category will not be changed.',
              ),
            if (result['model_agreement'] == 'disagreement')
              const Text(
                'The available models disagree. Review the complaint and category manually.',
              ),
            if (confidence != null && confidenceCalibrated)
              Text(
                'Model confidence ${(confidence * 100).toStringAsFixed(1)}% (not model accuracy).',
              )
            else if (confidence != null)
              const Text(
                'The model score has not been calibrated against independent test data.',
              ),
            const Text(
              'This is an unverified suggestion; review the category before submitting.',
            ),
            if (detections.isNotEmpty) ...[
              const SizedBox(height: 8),
              const Text(
                'Detected visual evidence (review manually):',
                style: TextStyle(fontWeight: FontWeight.w600),
              ),
              for (final detection in detections.take(5))
                if (detection is Map)
                  Text(
                    '${detection['label'] ?? 'Object'} · ${(((detection['confidence'] as num?)?.toDouble() ?? 0) * 100).toStringAsFixed(1)}%',
                  ),
            ],
            if (category != null)
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(
                  onPressed: () => setState(() => _selectedCategory = category),
                  child: const Text('Use suggestion'),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildAiFailure(AIAnalysisFailure failure) {
    final title = switch (failure.kind) {
      AIAnalysisFailureKind.invalidImage => 'Invalid image',
      AIAnalysisFailureKind.network => 'AI service connection failed',
      AIAnalysisFailureKind.api => 'AI analysis request failed',
    };
    final icon = switch (failure.kind) {
      AIAnalysisFailureKind.invalidImage => Icons.broken_image_outlined,
      AIAnalysisFailureKind.network => Icons.wifi_off_outlined,
      AIAnalysisFailureKind.api => Icons.cloud_off_outlined,
    };
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: AppColors.primary),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 4),
                  Text(failure.message),
                  const SizedBox(height: 4),
                  const Text(
                    'Your selected category is unchanged. You can still submit the complaint.',
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSubmitButton() {
    return ElevatedButton(
      onPressed: _isSubmitting ? null : _submitReport,
      style: ElevatedButton.styleFrom(
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(vertical: 16),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        elevation: 1,
      ),
      child: _isSubmitting
          ? const SizedBox(
              height: 22,
              width: 22,
              child: CircularProgressIndicator(
                strokeWidth: 2.5,
                color: Colors.white,
              ),
            )
          : const Text(
              'Submit Civic Report',
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
            ),
    );
  }
}
