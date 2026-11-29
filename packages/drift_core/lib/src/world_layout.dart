import 'dart:ui';

/// Stable virtual coordinates. No giant Stack; visible tiles are computed from
/// the viewport only, independent of how far the user has panned.
class WorldTile {
  const WorldTile({required this.column, required this.row,
    required this.rect, required this.artworkIndex});
  final int column;
  final int row;
  final Rect rect;
  final int artworkIndex;
  String get key => '$column:$row';
}

class InfiniteWorld {
  const InfiniteWorld();

  static const double columnWidth = 208;
  static const double gap = 5;
  static const int cycleLength = 32;

  static int _hash(int a, int b) {
    int h = ((a * 73856093) ^ (b * 19349663)) & 0x7fffffff;
    h ^= h >> 13;
    h = (h * 1274126177) & 0x7fffffff;
    h ^= h >> 16;
    return h & 0x7fffffff;
  }

  /// Height varies per column and tile, making a dense independent-column
  /// mosaic with narrow dark gutters rather than a uniform card grid.
  double _height(int column, int slot) =>
      126 + (_hash(column, slot) % 184).toDouble();

  double _cycleHeight(int column) {
    var height = 0.0;
    for (var i = 0; i < cycleLength; i++) {
      height += _height(column, i) + gap;
    }
    return height;
  }

  /// Sparse lookup is O(visible columns * visible rows), not O(distance).
  /// A strict cap also protects the image decoder during extreme zoom-outs.
  List<WorldTile> visible(Rect world, int artworkCount,
      {int limit = 180, Rect? priorityViewport}) {
    if (artworkCount == 0 || world.isEmpty || limit <= 0) return const [];
    final tiles = <WorldTile>[];
    final left = (world.left / (columnWidth + gap)).floor() - 1;
    final right = (world.right / (columnWidth + gap)).ceil() + 1;
    for (var column = left; column <= right; column++) {
      final cycleHeight = _cycleHeight(column);
      final startCycle = (world.top / cycleHeight).floor() - 1;
      final endCycle = (world.bottom / cycleHeight).ceil() + 1;
      for (var cycle = startCycle; cycle <= endCycle; cycle++) {
        var y = cycle * cycleHeight;
        for (var slot = 0; slot < cycleLength; slot++) {
          final height = _height(column, slot);
          final rect = Rect.fromLTWH(
            column * (columnWidth + gap).toDouble(), y,
            columnWidth, height,
          );
          if (rect.overlaps(world)) {
            final row = cycle * cycleLength + slot;
            tiles.add(WorldTile(column: column, row: row, rect: rect,
              artworkIndex: _hash(column + 4567, row - 891) % artworkCount));
            // Default callers keep the original fast bounded traversal.
            // With a priority viewport we collect the nearby overdraw too,
            // then choose on-screen tiles first. This prevents the 180-tile
            // limit from blanking the right side at low zoom.
            if (priorityViewport == null && tiles.length >= limit) {
              return tiles;
            }
          }
          y += height + gap;
        }
      }
    }
    if (priorityViewport != null && tiles.length > limit) {
      final center = priorityViewport.center;
      tiles.sort((a, b) {
        final aOnScreen = a.rect.overlaps(priorityViewport) ? 0 : 1;
        final bOnScreen = b.rect.overlaps(priorityViewport) ? 0 : 1;
        if (aOnScreen != bOnScreen) {
          return aOnScreen.compareTo(bOnScreen);
        }
        final aDistance = (a.rect.center - center).distanceSquared;
        final bDistance = (b.rect.center - center).distanceSquared;
        final difference = aDistance.compareTo(bDistance);
        if (difference != 0) return difference;
        final columns = a.column.compareTo(b.column);
        return columns != 0 ? columns : a.row.compareTo(b.row);
      });
      return tiles.take(limit).toList(growable: false);
    }
    return tiles;
  }
}

/// Optional artwork-aware masonry. Tiles have the EXACT aspect ratios of
/// their source images: an image fills its rect without cropping or letterbox.
///
/// Unlike [InfiniteWorld]'s legacy random-height layout, each column is a
/// deterministic repeating strip of source-proportioned paintings. A long
/// 256-work cycle permits constant-time jumps to arbitrarily distant world
/// coordinates, while binary search culls off-screen works. This option is
/// independent of camera controls and is disabled by default for GalleryDrift.
class AspectMasonryWorld {
  AspectMasonryWorld(List<double> sourceAspects,
      {this.tileWidth = columnWidth})
      : assert(tileWidth >= 64 && tileWidth <= 768),
        _aspects = List<double>.unmodifiable(sourceAspects.map((value) =>
            value.isFinite && value > 0 ? value : 1.0));

  static const double columnWidth = InfiniteWorld.columnWidth;
  // A nearly invisible two-pixel seam, not broad black empty cards.
  static const double gap = 2.0;
  static const int cycleLength = 256;
  static const int _cacheColumns = 24;

  /// Source-independent column width. Desktop Art Drift opts into a larger
  /// value; the 208dp legacy/mobile default and GalleryDrift stay unchanged.
  final double tileWidth;
  final List<double> _aspects;
  final Map<int, _AspectColumn> _columns = {};

  _AspectColumn _column(int column) {
    final cached = _columns.remove(column);
    if (cached != null) {
      _columns[column] = cached;
      return cached;
    }
    final indices = List<int>.generate(cycleLength, (slot) =>
        InfiniteWorld._hash(column + 4567, slot - 891) % _aspects.length);
    final prefix = List<double>.filled(cycleLength + 1, 0.0);
    for (var slot = 0; slot < cycleLength; slot++) {
      // The picture's original pixel ratio dictates its tile height. Do not
      // clamp portrait/landscape images into arbitrary card templates.
      prefix[slot + 1] = prefix[slot] +
          tileWidth / _aspects[indices[slot]] + gap;
    }
    final layout = _AspectColumn(indices, prefix);
    _columns[column] = layout;
    if (_columns.length > _cacheColumns) {
      _columns.remove(_columns.keys.first);
    }
    return layout;
  }

  /// Finds the first row with a bottom edge beyond [localY].
  static int _firstVisible(List<double> prefix, double localY) {
    var low = 0, high = cycleLength;
    while (low < high) {
      final mid = (low + high) ~/ 2;
      if (prefix[mid + 1] < localY) {
        low = mid + 1;
      } else {
        high = mid;
      }
    }
    return low;
  }

  List<WorldTile> visible(Rect world, {int limit = 180,
      Rect? priorityViewport}) {
    if (_aspects.isEmpty || world.isEmpty || limit <= 0) return const [];
    final tiles = <WorldTile>[];
    final pitch = tileWidth + gap;
    final left = (world.left / pitch).floor() - 1;
    final right = (world.right / pitch).ceil() + 1;
    for (var column = left; column <= right; column++) {
      final layout = _column(column);
      final totalHeight = layout.prefix.last;
      final startCycle = (world.top / totalHeight).floor();
      final endCycle = (world.bottom / totalHeight).floor();
      for (var cycle = startCycle; cycle <= endCycle; cycle++) {
        final baseY = cycle * totalHeight;
        final start = _firstVisible(layout.prefix, world.top - baseY);
        for (var slot = start; slot < cycleLength; slot++) {
          final top = baseY + layout.prefix[slot];
          if (top > world.bottom) break;
          final height = layout.prefix[slot + 1] -
              layout.prefix[slot] - gap;
          final rect = Rect.fromLTWH(column * pitch, top,
              tileWidth, height);
          if (!rect.overlaps(world)) continue;
          tiles.add(WorldTile(
            column: column, row: cycle * cycleLength + slot,
            rect: rect, artworkIndex: layout.indices[slot]));
          if (priorityViewport == null && tiles.length >= limit) {
            return tiles;
          }
        }
      }
    }
    if (priorityViewport != null && tiles.length > limit) {
      final center = priorityViewport.center;
      tiles.sort((a, b) {
        final priorityA = a.rect.overlaps(priorityViewport) ? 0 : 1;
        final priorityB = b.rect.overlaps(priorityViewport) ? 0 : 1;
        if (priorityA != priorityB) return priorityA.compareTo(priorityB);
        final diff = (a.rect.center - center).distanceSquared.compareTo(
            (b.rect.center - center).distanceSquared);
        if (diff != 0) return diff;
        final c = a.column.compareTo(b.column);
        return c != 0 ? c : a.row.compareTo(b.row);
      });
      return tiles.take(limit).toList(growable: false);
    }
    return tiles;
  }
}

class _AspectColumn {
  const _AspectColumn(this.indices, this.prefix);
  final List<int> indices;
  final List<double> prefix;
}

/// Source-agnostic, deterministic look-ahead for the paired Drift canvases.
/// The actual image loader stays with each consumer (museum vs local photos).
class DriftPrefetchPlan {
  DriftPrefetchPlan._();

  static Offset direction(Offset delta, {bool auto = false}) {
    if (auto) return const Offset(0, 1);
    if (delta.distanceSquared < 4) return Offset.zero;
    return delta / delta.distance;
  }

  static Rect window(Rect visible, Offset movement, {bool auto = false}) {
    final dir = direction(movement, auto: auto);
    const side = 0.65;
    const ahead = 0.9;
    return Rect.fromLTRB(
      visible.left - visible.width *
          (side + (-dir.dx).clamp(0.0, 1.0) * ahead),
      visible.top - visible.height *
          (side + (-dir.dy).clamp(0.0, 1.0) * ahead),
      visible.right + visible.width *
          (side + dir.dx.clamp(0.0, 1.0) * ahead),
      visible.bottom + visible.height *
          (side + dir.dy.clamp(0.0, 1.0) * ahead),
    );
  }

  static Offset focus(Rect visible, Offset movement, {bool auto = false}) {
    final dir = direction(movement, auto: auto);
    return visible.center + Offset(
        dir.dx * visible.width * 0.55,
        dir.dy * visible.height * 0.55);
  }
}
