import 'package:flutter/material.dart';

import '../models/artwork.dart';
import '../services/art_similar_research.dart';
import '../ui/artwork_preview_image.dart';
import '../ui/localization.dart';

/// ART_ONLY research affordance. It is not mounted in release builds.
abstract final class ArtSimilarResearchSheet {
  static Future<Artwork?> show(
    BuildContext context, {
    required Artwork source,
    required List<Artwork> catalog,
  }) async {
    if (!ArtSimilarResearch.enabled) return null;
    final candidates = ArtSimilarResearch.candidates(
      source, catalog,
      hasPreview: (art) => ArtworkPreviewImage.bundledAssetFor(art) != null,
    );
    if (candidates.isEmpty) return null;
    return showModalBottomSheet<Artwork>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      showDragHandle: true,
      backgroundColor: const Color(0xFF20212A),
      builder: (context) => FractionallySizedBox(
        heightFactor: 0.67,
        child: ValueListenableBuilder<String>(
          valueListenable: ArtDriftLocale.current,
          builder: (context, _, child) => Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 6, 20, 8),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(ArtDriftLocale.text('similarResearchTitle'),
                    style: Theme.of(context).textTheme.titleLarge?.copyWith(
                      color: Colors.white)),
                  const SizedBox(height: 4),
                  Text(ArtDriftLocale.text('similarResearchNotice'),
                    style: const TextStyle(
                      color: Color(0xFFD8BCA2), fontSize: 12)),
                ],
              ),
            ),
            Expanded(child: ListView.builder(
              key: const Key('artdrift-similar-research-list'),
              itemCount: candidates.length,
              itemBuilder: (context, index) {
                final artwork = candidates[index];
                return ListTile(
                  key: Key('artdrift-similar-${artwork.catalogKey}'),
                  contentPadding: const EdgeInsets.symmetric(
                    horizontal: 20, vertical: 6),
                  leading: SizedBox(
                    width: 58, height: 66,
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: ArtworkPreviewImage(
                        artwork: artwork,
                        fit: BoxFit.cover,
                        cacheWidth: 120,
                      ),
                    ),
                  ),
                  title: Text(artwork.title,
                    maxLines: 2, overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Colors.white)),
                  subtitle: Text(artwork.artist,
                    maxLines: 1, overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Colors.white70)),
                  trailing: const Icon(Icons.chevron_right_rounded,
                    color: Colors.white54),
                  onTap: () => Navigator.pop(context, artwork),
                );
              },
            )),
          ]),
        ),
      ),
    );
  }
}
