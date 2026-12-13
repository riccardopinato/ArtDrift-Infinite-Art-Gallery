import '../models/artwork.dart';

/// TAI-036 assistant-reviewed thumbnail shortlist. Research ONLY.
///
/// This is NOT the approved visual-neighbor index: no curator approval,
/// high-resolution source proof, commercial model rights or distribution
/// clearance has been established. A normal release cannot reveal it.
/// No weights, embeddings, images, permissions or network calls are added.
abstract final class ArtSimilarResearch {
  static const bool enabled = bool.fromEnvironment(
    'ARTDRIFT_ENABLE_TAI036_RESEARCH', defaultValue: false,
  );

  static const Map<String, List<String>> candidateKeys = {
    'aic:100191': <String>['aic:81545'],
    'aic:103139': <String>['aic:20701'],
    'aic:111623': <String>['aic:94127'],
    'aic:111632': <String>['aic:20535'],
    'aic:127643': <String>['aic:7634'],
    'aic:156596': <String>['aic:16549'],
    'aic:16544': <String>['aic:20701', 'aic:103139'],
    'aic:20534': <String>['aic:265263', 'aic:94240'],
    'aic:20535': <String>['aic:111632', 'aic:20545', 'aic:100476'],
    'aic:20545': <String>['aic:20535'],
    'aic:20701': <String>['aic:103139', 'aic:16544'],
    'aic:44065': <String>['aic:72183'],
    'aic:4758': <String>['aic:65845'],
    'aic:65845': <String>['aic:4758', 'aic:111623'],
    'aic:7634': <String>['aic:127643'],
    'aic:81545': <String>['aic:100191'],
    'aic:81576': <String>['aic:4749', 'aic:80499'],
    'aic:87045': <String>['aic:265263'],
    'aic:87088': <String>['aic:105462'],
    'aic:94127': <String>['aic:111623'],
    'aic:94240': <String>['aic:198905', 'aic:20534'],
  };

  static List<Artwork> candidates(
    Artwork source,
    Iterable<Artwork> catalog, {
    required bool Function(Artwork) hasPreview,
  }) {
    if (!enabled || source.museumSource != 'aic' ||
        !source.publicDomain || !source.displayable ||
        !hasPreview(source)) return const <Artwork>[];
    final targets = candidateKeys[source.catalogKey];
    if (targets == null || targets.isEmpty) return const <Artwork>[];
    final byKey = <String, Artwork>{
      for (final work in catalog)
        if (work.museumSource == 'aic' && work.publicDomain &&
            work.displayable && hasPreview(work)) work.catalogKey: work,
    };
    return List<Artwork>.unmodifiable(<Artwork>[
      for (final key in targets)
        if (key != source.catalogKey && byKey.containsKey(key)) byKey[key]!,
    ]);
  }
}
