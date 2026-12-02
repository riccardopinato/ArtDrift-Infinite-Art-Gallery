import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_web_plugins/url_strategy.dart';
import 'package:flutter/painting.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'canvas/infinite_gallery.dart';
import 'screens/search_sheet.dart';
import 'screens/doppleganger.dart';
import 'screens/collection_canvas.dart';
import 'screens/fasttrack_canvas.dart';
import 'screens/world_tour_canvas.dart';
import 'collections/art_collections.dart';
import 'screens/settings_sheet.dart';
import 'screens/favorites_sheet.dart';
import 'ui/gallery_toolbar.dart';
import 'ui/localization.dart';
import 'ui/museum_portal.dart';
import 'models/artwork.dart';
import 'screens/artwork_detail.dart';
import 'ui/tile_origin_flight.dart';
import 'services/catalog_service.dart';
import 'services/favorites.dart';
import 'services/artdrift_account.dart';
import 'services/favorite_cloud_sync.dart';
import 'services/art_offline_thumbnail_index.dart';
import 'services/art_visual_color_selection.dart';
import 'services/art_joyful_palette.dart';
import 'services/art_mobile_canvas_selection.dart';
import 'services/art_museum_diversity.dart';
import 'services/art_joyful_start.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (kIsWeb && ArtDriftAccount.configured) usePathUrlStrategy();
  await ArtDriftLocale.initialize();
  await ArtDriftAccount.instance.initialize();
  PaintingBinding.instance.imageCache.maximumSize = 110;
  PaintingBinding.instance.imageCache.maximumSizeBytes = 48 * 1024 * 1024;
  runApp(const ArtDriftApp());
}

class ArtDriftApp extends StatelessWidget {
  const ArtDriftApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'ArtDrift — Infinite Art Gallery',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      brightness: Brightness.dark,
      scaffoldBackgroundColor: const Color(0xFF101117),
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xFFE5C8A5),
        brightness: Brightness.dark),
    ),
    home: const GalleryHome(),
  );
}

class GalleryHome extends StatefulWidget {
  const GalleryHome({super.key});
  @override
  State<GalleryHome> createState() => _GalleryHomeState();
}

class _GalleryHomeState extends State<GalleryHome> {
  final CatalogService _catalog = CatalogService();
  final Favorites _favorites = Favorites();
  late final FavoriteSyncController _sync = FavoriteSyncController(
    favorites: _favorites, account: ArtDriftAccount.instance);
  String? _seenAccountId;
  List<Artwork> _artworks = [];
  List<Artwork> _canvasArtworks = [];
  Offset? _launchWorldCenter;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _seenAccountId = ArtDriftAccount.instance.userId;
    ArtDriftAccount.instance.addListener(_accountChanged);
    _sync.addListener(_syncChanged);
    _sync.start();
    _initialize();
  }

  void _syncChanged() {
    if (mounted) setState(() {});
  }

  void _accountChanged() {
    final next = ArtDriftAccount.instance.userId;
    if (next == _seenAccountId) return;
    _seenAccountId = next;
    unawaited(_sync.bindAccount(next).catchError((Object _) {}));
  }

  Future<void> _initialize({bool refresh = false}) async {
    setState(() { _loading = true; _error = null; });
    try {
      await _favorites.load();
      try {
        await _sync.bindAccount(ArtDriftAccount.instance.userId);
      } catch (_) {
        // Never block offline museum usage on optional sync.
      }
      // Fetch a tiny same-origin index before mounting remote image widgets.
      await ArtOfflineThumbnailIndex.instance.initialize();
      final works = await _catalog.load(refresh: refresh);
      // First installs get a carefully selected, image-backed color canvas.
      // Saved artdrift.camera coordinates or ID playlists retain the exact
      // previous ordering so no user's existing world tiles are remapped.
      // Read-only pixel chroma scores are bound to an exact catalog identity.
      // Fail closed to the previous vetted 2,400-ID manifest on any mismatch.
      final pixelScores = await ArtJoyfulPalette.load(works);
      final measured = ArtJoyfulPalette.select(works, pixelScores);
      final color = measured.isNotEmpty ? measured :
          await ArtVisualColorSelection.select(works);
      final canvas = await ArtMobileCanvasSelection.select(works,
        initialColorPlaylist: color);
      if (!mounted) return;
      var launch = _launchWorldCenter;
      if (launch == null) {
        try {
          final prefs = await SharedPreferences.getInstance();
          if (prefs.getBool(ArtJoyfulStart.enabledKey) == true) {
            launch = await ArtJoyfulStart.chooseForLaunch(canvas,
              viewport: MediaQuery.sizeOf(context), pixelScores: pixelScores);
          }
        } catch (_) {
          // Preference failures do not block the original offline canvas.
        }
      }
      if (!mounted) return;
      setState(() {
        _artworks = works;
        _canvasArtworks = canvas;
        _launchWorldCenter = launch;
        _loading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() { _loading = false; _error = '$error'; });
    }
  }

  void _openDoppleganger() {
    if (!mounted) return;
    Navigator.of(context).push<void>(MaterialPageRoute(
      builder: (_) => const DopplegangerScreen()));
  }

  void _openFastTrack() {
    if (!mounted) return;
    final paintings = _artworks.where((art) =>
      art.museumSource == 'cleveland' &&
      art.sourceIdentity.startsWith('cleveland:') &&
      art.rightsLicense == 'CC0').toList(growable:false);
    if (paintings.length != 300) return;
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => FastTrackCanvasScreen(
        artworks: paintings,
        onOpen: _openArtworkInGroup,
        onOpenAtRect: (art, rect, group) =>
          _openArtworkInGroup(art, group, tileRect: rect),
      ),
    ));
  }

  void _openWorldTour() {
    // Opt-in Art-only world: no mutation to the pinned Home source IDs or
    // artdrift.camera. All tiles are backed by existing local thumbnails.
    final artworks = ArtMuseumDiversity.select(_artworks,
      maxPerMuseum: 160,
      hasPreview: (art) => art.hasBundledPreview ||
          ArtOfflineThumbnailIndex.instance.has(art));
    if (artworks.length < 2 || !mounted) return;
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => ArtWorldTourCanvasScreen(
        artworks: artworks,
        onOpen: _openArtworkInGroup,
        onOpenAtRect: (art, rect, group) =>
            _openArtworkInGroup(art, group, tileRect: rect),
      ),
    ));
  }

  Future<void> _openSearch() async {
    final collectionArtworks = _artworks.where((art) =>
      art.hasBundledPreview || ArtOfflineThumbnailIndex.instance.has(art))
      .toList(growable: false);
    final selected = await showArtSearchSheet(context, _artworks,
      collectionCatalog: collectionArtworks,
      onOpenCollection: _openCollection,
      onOpenWorldTour: _openWorldTour,
      onOpenDoppleganger: _openDoppleganger,
      onOpenFastTrack: _artworks.where((art) =>
        art.museumSource == 'cleveland' &&
        art.sourceIdentity.startsWith('cleveland:') &&
        art.rightsLicense == 'CC0').length == 300 ? _openFastTrack : null);
    if (!mounted || selected == null) return;
    _open(selected);
  }

  Future<void> _toggleFavorite(Artwork artwork) async {
    try {
      await _sync.toggleFavorite(artwork);
    } catch (_) {
      if (mounted) ScaffoldMessenger.maybeOf(context)?.showSnackBar(
        const SnackBar(content: Text(
          'Preferito locale salvato, sincronizzazione da riprovare.')));
    }
    if (mounted) setState(() {});
  }

  Future<void> _openFavorites() async {
    final selected = await showArtFavoritesSheet(context,
      favorites: _favorites, catalog: _artworks,
      onToggleFavorite: _toggleFavorite,
      changes: _sync);
    if (!mounted || selected == null) return;
    _open(selected);
  }

  void _open(Artwork artwork) => _openArtworkInGroup(artwork, _artworks);

  void _openCollection(ArtCollection collection) {
    final available = _artworks.where((art) =>
      art.hasBundledPreview || ArtOfflineThumbnailIndex.instance.has(art));
    final works = ArtCollections.members(collection, available);
    if (works.isEmpty || !mounted) return;
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => ArtCollectionCanvasScreen(
        collection: collection, artworks: works,
        onOpen: _openArtworkInGroup,
        onOpenAtRect: _openCollectionFromTile,
      ),
    ));
  }

  void _openCollectionFromTile(Artwork artwork,
      Rect origin, List<Artwork> collection) {
    _openArtworkInGroup(artwork, collection, tileRect: origin);
  }

  void _openArtworkInGroup(Artwork artwork, List<Artwork> artworks,
      {Rect? tileRect}) {
    final index = artworks.indexWhere((a) => a.catalogKey == artwork.catalogKey);
    final group = index < 0 ? <Artwork>[artwork] : artworks;
    final start = index < 0 ? 0 : index;
    final identity = ValueNotifier<String>(artwork.catalogKey);
    final motionDisabled = MediaQuery.disableAnimationsOf(context);
    final route = PageRouteBuilder<void>(
      pageBuilder: (context, animation, secondaryAnimation) => ArtworkDetail(
        artworks: group,
        initialIndex: start,
        isFavorite: _favorites.contains,
        onToggleFavorite: _toggleFavorite,
        onArtworkChanged: (next) => identity.value = next.catalogKey,
      ),
      transitionsBuilder: (context, animation, secondaryAnimation, child) =>
        tileRect == null
            ? FadeTransition(opacity: animation, child: child)
            : TileOriginFlight(
                animation: animation,
                originRect: tileRect,
                originArtwork: artwork,
                originalArtworkKey: artwork.catalogKey,
                currentArtworkKey: identity,
                child: child,
              ),
      transitionDuration: motionDisabled ? Duration.zero
          : const Duration(milliseconds: 330),
      reverseTransitionDuration: motionDisabled ? Duration.zero
          : const Duration(milliseconds: 300),
    );
    Navigator.of(context).push(route);
    route.completed.then((_) => identity.dispose());
  }

  @override
  void dispose() {
    ArtDriftAccount.instance.removeListener(_accountChanged);
    _sync.removeListener(_syncChanged);
    _sync.dispose();
    _catalog.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const MuseumPortal.loading();
    if (_error != null || _artworks.isEmpty) {
      return MuseumPortal.unavailable(onRetry: _initialize);
    }
    return Scaffold(body: Stack(fit: StackFit.expand, children: [
      InfiniteGallery(
        artworks: _canvasArtworks,
        onOpen: _open,
        initialWorldCenter: _launchWorldCenter,
        onOpenAtRect: (artwork, rect) =>
            _openArtworkInGroup(artwork, _artworks, tileRect: rect),
      ),
      Positioned(top: 0, left: 0, right: 0,
        child: SafeArea(bottom: false, child: ArtDriftToolbar(
          onSearch: _openSearch,
          onWorldTour: _openWorldTour,
          onFavorites: _openFavorites,
          onSettings: () => showArtDriftSettings(context, sync: _sync),
        ))),
    ]));
  }
}
