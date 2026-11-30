import '../models/artwork.dart';

/// Builds an image-backed, source-balanced Art-only discovery playlist.
///
/// This never mutates the canonical catalogue, existing home playlist or the
/// saved artdrift.camera. Use a distinct camera key for the resulting canvas.
/// Artwork selection is deterministic for the same ordered input and quotas.
/// The virtual world may still repeat artworks at distant hashed coordinates.
abstract final class ArtMuseumDiversity {
  static List<Artwork> select(
    Iterable<Artwork> catalog, {
    bool Function(Artwork)? hasPreview,
    int maxPerMuseum = 160,
  }) {
    if (maxPerMuseum < 1) {
      throw ArgumentError.value(maxPerMuseum, 'maxPerMuseum',
          'Must be positive');
    }
    final pools = <String, List<Artwork>>{};
    final seen = <String>{};
    for (final art in catalog) {
      if (!art.displayable ||
          !(hasPreview?.call(art) ?? art.hasBundledPreview) ||
          !seen.add(art.catalogKey)) continue;
      final museum = art.displayedMuseum.trim();
      if (museum.isEmpty) continue;
      final pool = pools.putIfAbsent(museum, () => <Artwork>[]);
      if (pool.length < maxPerMuseum) pool.add(art);
    }
    if (pools.isEmpty) return const <Artwork>[];
    // Keep the museum order independent of the order in which the source
    // packs happened to be appended. Preserve the input order within a museum.
    final museums = pools.keys.toList()..sort();
    final selected = <Artwork>[];
    for (var index = 0; index < maxPerMuseum; index++) {
      for (final museum in museums) {
        final pool = pools[museum]!;
        if (index < pool.length) selected.add(pool[index]);
      }
    }
    return List<Artwork>.unmodifiable(selected);
  }
}
