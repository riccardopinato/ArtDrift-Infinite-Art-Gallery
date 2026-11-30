import 'entitlement.dart';

/// App-native ad-safe surfaces. The art canvas is deliberately NOT ad inventory.
/// In particular, never turn paintings into misleading banner-ad tiles.
enum ArtDriftAdSurface {
  infiniteCanvas,
  worldTourCanvas,
  collectionCanvas,
  paintingDetail,
  searchResults,
  favorites,
  settings,
  staticMuseumGuide,
}

enum ArtDriftAdFormat { anchoredBanner, nativeCard, interstitial }

/// Fail-closed gate evaluated *before* initializing/loading an ad placement.
///
/// A real AdMob adapter must supply SDK/UMP and current purchase facts. Merely
/// importing this policy never initializes an SDK, transmits data or serves ads.
/// An unverified purchase candidate is treated as ad-free while it is checked,
/// but never unlocked as Pro by this policy.
class ArtDriftAdEligibility {
  const ArtDriftAdEligibility({
    required this.surface,
    required this.format,
    required this.entitlement,
    required this.adMobConfigured,
    required this.consentCanRequestAds,
    required this.hasSeparateAdRegion,
    required this.isAndroid,
    this.userIsInteracting = false,
    this.purchaseVerificationPending = false,
  });

  final ArtDriftAdSurface surface;
  final ArtDriftAdFormat format;
  final ArtDriftEntitlement entitlement;
  final bool adMobConfigured;
  final bool consentCanRequestAds;
  final bool hasSeparateAdRegion;
  final bool isAndroid;
  final bool userIsInteracting;
  final bool purchaseVerificationPending;

  bool get mayRequestAd {
    // All acquisition channels remain off until a real tested publisher ID,
    // a verified consent flow and purchase-state restoration are available.
    if (!isAndroid || !adMobConfigured || !consentCanRequestAds ||
        !hasSeparateAdRegion || userIsInteracting ||
        purchaseVerificationPending) return false;

    // Avoid ad requests for holders of validated Pro AND unresolved Pro
    // purchase candidates; entitlement unlocking is handled separately.
    if (entitlement.suppressAds ||
        entitlement.plan == ArtDriftPlan.proLifetime) return false;

    // Only a fixed, clearly separated guide section can use a banner.
    // No interstitial interruptions, embedded image tiles or interactive UI.
    return surface == ArtDriftAdSurface.staticMuseumGuide &&
        format == ArtDriftAdFormat.anchoredBanner;
  }
}
