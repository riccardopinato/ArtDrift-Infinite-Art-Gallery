import 'package:artdrift/ui/localization.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    ArtDriftLocale.current.value = 'it';
    SharedPreferences.setMockInitialValues({});
  });
  tearDown(() {
    ArtDriftLocale.current.value = 'it';
    SharedPreferences.setMockInitialValues({});
  });

  test('malformed startup locale stays untouched until explicit selection',
      () async {
    SharedPreferences.setMockInitialValues({
      'artdrift.locale': 17,
      'artdrift.unrelated': 'keep',
    });

    await ArtDriftLocale.initialize();
    expect(ArtDriftLocale.current.value, 'it');
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.get('artdrift.locale'), 17);
    expect(prefs.getString('artdrift.unrelated'), 'keep');

    await ArtDriftLocale.select('fr');
    expect(ArtDriftLocale.current.value, 'fr');
    expect(prefs.getString('artdrift.locale'), 'fr');
    expect(prefs.getString('artdrift.unrelated'), 'keep');
  });

  test('unavailable preferences do not strand fresh startup', () async {
    var reads = 0;
    await ArtDriftLocale.initialize(readPreferences: () async {
      reads++;
      throw StateError('synthetic unavailable preferences');
    });
    expect(reads, 1);
    expect(ArtDriftLocale.current.value, 'it');
  });

  test('transient read failure preserves confirmed language and durable data',
      () async {
    SharedPreferences.setMockInitialValues({
      'artdrift.locale': 'de',
      'artdrift.unrelated': 'keep',
    });
    await ArtDriftLocale.initialize();
    expect(ArtDriftLocale.current.value, 'de');

    await ArtDriftLocale.initialize(readPreferences: () async {
      throw StateError('synthetic unavailable preferences');
    });
    expect(ArtDriftLocale.current.value, 'de');
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getString('artdrift.locale'), 'de');
    expect(prefs.getString('artdrift.unrelated'), 'keep');

    await ArtDriftLocale.initialize();
    expect(ArtDriftLocale.current.value, 'de');
    await ArtDriftLocale.select('en');
    expect(ArtDriftLocale.current.value, 'en');
    expect(prefs.getString('artdrift.locale'), 'en');
    expect(prefs.getString('artdrift.unrelated'), 'keep');
  });
}
