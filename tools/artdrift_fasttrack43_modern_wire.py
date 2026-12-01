"""Wire a successful modern-only import into Flutter and reconcile count contracts."""
import json,re
from pathlib import Path
from artdrift_fasttrack43_modern import PACK,AUDIT
root=Path(".")
audit=json.loads((root/AUDIT).read_text())
counts=audit["counts"];n=counts.get("lenbachhaus",0);p=counts.get("parismusees",0)
def patch(path,a,b):
    f=root/path;s=f.read_text()
    if a not in s:raise ValueError("Missing integration anchor: "+path+" "+a)
    f.write_text(s.replace(a,b))
cp=root/"test/support/fasttrack_counts.dart";s=cp.read_text()
if p:
    for name in ("fastTrackParisMuseesNetNewCount","fastTrackParisMuseesPinnedCount"):
        s,k=re.subn(r"const int "+name+r" = (\d+);",lambda m:"const int "+name+" = "+str(int(m[1])+p)+";",s)
        assert k==1
if n:
    s+="\nconst int fastTrackLenbachhausCount = "+str(n)+";\n"
cp.write_text(s)
if n:
    patch("pubspec.yaml","    - assets/museums/catalog_fasttrack_color_20261201_001.json","    - assets/museums/catalog_fasttrack_color_20261201_001.json\n    - "+PACK)
    patch("lib/museums/museum_catalog.dart","      'assets/museums/catalog_fasttrack_color_20261201_001.json',","      'assets/museums/catalog_fasttrack_color_20261201_001.json',\n      '"+PACK+"',")
    patch("lib/museums/museum_catalog.dart","          file.contains('/catalog_fasttrack_color_') ||","          file.contains('/catalog_fasttrack_color_') ||\n          file.contains('/catalog_fasttrack_modern_lenbachhaus_') ||")
    patch("lib/models/artwork.dart","    if (museumSource == 'parismusees') return parisMuseesRightsEvidenceComplete;","    if (museumSource == 'lenbachhaus') {\n      final native = int.tryParse(museumNativeId);\n      final uri = Uri.tryParse(remoteMuseumUrl);\n      return native != null && id == 17000000000 + native &&\n          sourceIdentity == 'lenbachhaus:' + museumNativeId &&\n          artworkType == 'Painting' && pixelManifestAdditive && hasBundledPreview &&\n          rightsLicense == 'CC0' &&\n          imageLicenseUrl == 'https://creativecommons.org/publicdomain/zero/1.0/' &&\n          rightsReviewReference == 'docs/evidence/ARTDRIFT_FASTTRACK43_MODERN_20261201.json' &&\n          uri != null && uri.scheme == 'https' && uri.host == 'www.lenbachhaus.de' &&\n          uri.userInfo.isEmpty && (!uri.hasPort || uri.port == 443) &&\n          uri.path.endsWith('-' + museumNativeId) && rightsEvidenceUrl == remoteMuseumUrl &&\n          officialImageUrl(remotePreviewUrl, 'lenbachhaus') && remoteFullUrl == remotePreviewUrl;\n    }\n    if (museumSource == 'parismusees') return parisMuseesRightsEvidenceComplete;")
    patch("lib/models/artwork.dart","      'aic': {'www.artic.edu'},","      'aic': {'www.artic.edu'},\n      'lenbachhaus': {'www.lenbachhaus.de'},")
    patch("lib/models/artwork.dart","    if (museum == 'parismusees' &&","    if (museum == 'lenbachhaus' && !uri.path.startsWith('/fileadmin/')) return false;\n    if (museum == 'parismusees' &&")
    patch("lib/models/artwork.dart","      'met': {'www.metmuseum.org','metmuseum.org'},","      'met': {'www.metmuseum.org','metmuseum.org'},\n      'lenbachhaus': {'www.lenbachhaus.de'},")
    patch("lib/models/artwork.dart","      'met':'https://www.metmuseum.org/',","      'met':'https://www.metmuseum.org/',\n      'lenbachhaus':'https://www.lenbachhaus.de/',")
    for f in (root/"test").glob("*.dart"):
        v=f.read_text()
        if "+fastTrackColorCount+fastTrackYaleCount" in v:
            f.write_text(v.replace("+fastTrackColorCount+fastTrackYaleCount","+fastTrackColorCount+fastTrackLenbachhausCount+fastTrackYaleCount"))
    patch("test/museum_catalog_test.dart","+fastTrackColorClevelandCount);","+fastTrackColorClevelandCount+fastTrackLenbachhausCount);")
    patch("test/museum_catalog_test.dart","32000 * fastTrackColorClevelandCount));","32000 * fastTrackColorClevelandCount + 32000 * fastTrackLenbachhausCount));")
    (root/"test/fasttrack43_lenbachhaus_catalog_test.dart").write_text("""import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';
void main(){
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Lenbachhaus actual CC0 local images and runtime admission',() async{
    final rows=jsonDecode(await rootBundle.loadString('"""+PACK+"""')) as List;
    expect(rows.length,fastTrackLenbachhausCount);
    final keys=<String>{};
    for(final r in rows){
      final a=Artwork.fromJson((r as Map).cast<String,dynamic>());
      expect(a.displayable,isTrue);
      expect(a.hasBundledPreview,isTrue);
      expect(a.rightsLicense,'CC0');
      expect(keys.add(a.catalogKey),isTrue);
      expect(a.museumUrl,startsWith('https://www.lenbachhaus.de/'));
      final data=await rootBundle.load(a.bootstrapAsset);
      expect(data.lengthInBytes,inInclusiveRange(201,32000));
      expect(Artwork.fromJson({...a.toJson(),'rights_license':'CC BY-NC'}).displayable,isFalse);
    }
    final all=await const MuseumCatalog().bundled();
    expect(all.where((a)=>a.museumSource=='lenbachhaus').length,rows.length);
  });
}
""")
print("MODERN_FLUTTER_WIRING",n,p)
