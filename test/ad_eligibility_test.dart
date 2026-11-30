import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/monetization/ad_eligibility.dart';
import 'package:artdrift/monetization/entitlement.dart';

void main() {
  const free = ArtDriftEntitlement(
    plan: ArtDriftPlan.free,
    source: ArtDriftEntitlementSource.localDefault,
  );
  final pro = ArtDriftEntitlement(
    plan: ArtDriftPlan.proLifetime,
    source: ArtDriftEntitlementSource.providerVerified,
    verifiedAt: DateTime.utc(2026, 11, 30),
  );

  ArtDriftAdEligibility ad({
    ArtDriftAdSurface surface = ArtDriftAdSurface.staticMuseumGuide,
    ArtDriftAdFormat format = ArtDriftAdFormat.anchoredBanner,
    ArtDriftEntitlement entitlement = free,
    bool configured = true,
    bool consent = true,
    bool separated = true,
    bool android = true,
    bool interacting = false,
    bool purchasePending = false,
  }) => ArtDriftAdEligibility(
    surface: surface,
    format: format,
    entitlement: entitlement,
    adMobConfigured: configured,
    consentCanRequestAds: consent,
    hasSeparateAdRegion: separated,
    isAndroid: android,
    userIsInteracting: interacting,
    purchaseVerificationPending: purchasePending,
  );

  test('No ad can be requested before real provider integration', () {
    expect(ProAccess.adProviderConfigured, isFalse);
    expect(ProAccess.mayRequestAds, isFalse);
    expect(ad(configured: false).mayRequestAd, isFalse);
  });

  test('ads suppressed for verified, cached, or pending Pro', () {
    expect(ad(entitlement: pro).mayRequestAd, isFalse);
    final cached = ArtDriftEntitlement(
      plan: ArtDriftPlan.proLifetime,
      source: ArtDriftEntitlementSource.offlineCache,
      verifiedAt: DateTime.utc(2026, 11, 30),
    );
    expect(ad(entitlement: cached).mayRequestAd, isFalse);
    expect(ad(purchasePending: true).mayRequestAd, isFalse);
    expect(ad(entitlement: const ArtDriftEntitlement(
      plan: ArtDriftPlan.proLifetime,
      source: ArtDriftEntitlementSource.unknown,
    )).mayRequestAd, isFalse);
  });

  test('Never insert ads in art canvas, details, search, or settings', () {
    for (final surface in ArtDriftAdSurface.values) {
      if (surface == ArtDriftAdSurface.staticMuseumGuide) continue;
      expect(ad(surface: surface).mayRequestAd, isFalse,
          reason: surface.toString());
    }
  });

  test('Only a separated, consented, static guide banner is eligible', () {
    expect(ad().mayRequestAd, isTrue);
    expect(ad(consent: false).mayRequestAd, isFalse);
    expect(ad(separated: false).mayRequestAd, isFalse);
    expect(ad(interacting: true).mayRequestAd, isFalse);
    expect(ad(android: false).mayRequestAd, isFalse);
    expect(ad(format: ArtDriftAdFormat.nativeCard).mayRequestAd, isFalse);
    expect(ad(format: ArtDriftAdFormat.interstitial).mayRequestAd, isFalse);
  });
}
