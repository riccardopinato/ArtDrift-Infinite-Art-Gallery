import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/artwork.dart';

/// Provider-qualified favorite IDs and locally cached artwork metadata.
/// Legacy AIC numeric IDs are migrated without resetting prior preferences.
class Favorites {
  static const legacyKey = 'artdrift.favorites.v1';
  static const keysKey = 'artdrift.favorites.keys.v2';
  static const snapshotsKey = 'artdrift.favorites.snapshots.v2';

  final Set<String> keys = <String>{};
  final Map<String, Artwork> _snapshots = <String, Artwork>{};

  Future<void> load() async {
    keys.clear();
    _snapshots.clear();
    final prefs = await SharedPreferences.getInstance();
    final v2 = prefs.getStringList(keysKey);
    if (v2 == null) {
      keys.addAll((prefs.getStringList(legacyKey) ?? const <String>[])
          .map(int.tryParse).whereType<int>().map((id) => 'aic:$id'));
    } else {
      keys.addAll(v2);
    }
    // The snapshots are optional cache data. Typed getters throw on a
    // wrong stored preference type; this must not block gallery startup.
    final raw = prefs.get(snapshotsKey);
    if (raw is! String) return;
    final Object? decoded;
    try {
      decoded = jsonDecode(raw);
    } on FormatException {
      return; // Keep saved keys and the original optional cache unchanged.
    }
    if (decoded is! Map) return;
    for (final entry in decoded.entries) {
      final key = entry.key;
      final value = entry.value;
      if (key is! String || !keys.contains(key) || value is! Map) continue;
      try {
        final row = Map<String, dynamic>.from(value);
        // JSON exponent overflow can yield a non-finite number. The
        // Artwork model calls toInt() for ID and thumbnail dimensions;
        // reject only that malformed cache row rather than abort later rows.
        final thumb = row['thumbnail'];
        final numbers = <Object?>[
          row['id'],
          if (thumb is Map) thumb['width'],
          if (thumb is Map) thumb['height'],
        ];
        if (numbers.any((number) => number is num && !number.isFinite)) continue;
        final art = Artwork.fromJson(row);
        if (art.catalogKey == key) _snapshots[key] = art;
      } on FormatException {
        // Skip the malformed row, not subsequent valid favorites.
      } on TypeError {
        // Skip incompatible metadata; recoverable keys stay selected.
      }
    }
  }

  bool contains(Artwork artwork) => keys.contains(artwork.catalogKey);

  List<Artwork> savedFrom(List<Artwork> catalog) {
    final byKey = <String, Artwork>{
      ..._snapshots,
      for (final artwork in catalog) artwork.catalogKey: artwork,
    };
    return <Artwork>[
      for (final key in keys)
        if (byKey.containsKey(key)) byKey[key]!,
    ];
  }

  Future<void> toggle(Artwork artwork) async {
    final key = artwork.catalogKey;
    if (keys.remove(key)) {
      _snapshots.remove(key);
    } else {
      keys.add(key);
      _snapshots[key] = artwork;
    }
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(keysKey, keys.toList()..sort());
    await prefs.setString(snapshotsKey, jsonEncode({
      for (final entry in _snapshots.entries)
        if (keys.contains(entry.key)) entry.key: entry.value.toJson(),
    }));
  }
}
