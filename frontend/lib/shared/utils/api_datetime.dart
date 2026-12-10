/// The API stores UTC timestamps without a zone suffix. Parse them as UTC so
/// `toLocal()` shows the correct local (e.g. IST) time in the browser.
DateTime? parseApiDateTime(Object? value) {
  if (value is! String || value.trim().isEmpty) return null;
  final text = value.trim();
  final hasZone = RegExp(r'(Z|[+-]\d{2}:?\d{2})$').hasMatch(text);
  return DateTime.tryParse(hasZone ? text : '${text}Z');
}
