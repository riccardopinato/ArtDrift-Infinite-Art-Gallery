import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../canvas/infinite_gallery.dart';
import '../models/artwork.dart';
import '../services/palette_index.dart';
import '../services/art_joyful_palette.dart';
import '../ui/localization.dart';

class PaletteCanvasScreen extends StatefulWidget {
  const PaletteCanvasScreen({super.key, required this.artworks,
    required this.onOpen, required this.onOpenAtRect,
    this.initialIndex, this.indexLoader});
  final List<Artwork> artworks;
  final void Function(Artwork, List<Artwork>) onOpen;
  final void Function(Artwork, Rect, List<Artwork>) onOpenAtRect;
  /// Test-only injection; production builds always load the source-pixel index.
  @visibleForTesting
  final PaletteIndex? initialIndex;
  /// Allows deterministic widget tests of pending first-visit indexing.
  @visibleForTesting
  final Future<PaletteIndex> Function(
      List<Artwork>, void Function(int, int))? indexLoader;
  @override
  State<PaletteCanvasScreen> createState() => _PaletteCanvasScreenState();
}
class _PaletteCanvasScreenState extends State<PaletteCanvasScreen> {
  static const _savedKey = 'artdrift.palette.saved.v1';
  final _colors = <int>[0xBD6C54, 0xD8AE61, 0x617A73];
  final _saved = <List<int>>[];
  PaletteIndex? _index;
  List<Artwork>? _matches;
  PaletteMatchMode _mode = PaletteMatchMode.any;
  double _tolerance = .5;
  int _done = 0, _total = 0;
  bool _loading = true;
  bool _pendingApply = false;
  String? _error;

  static const _presets = <List<int>>[
    [0xC95A54, 0xE4A75D, 0xF5D0A1],
    [0x1B5869, 0x4C8B99, 0xB0D8D6],
    [0x4E6145, 0xA1B68B, 0xD8CDA0],
    [0x573C78, 0xC68DB8, 0xE7B8C2],
    [0x292D38, 0x77777A, 0xE8DCCB],
  ];
  static const _copy = <String,List<String>>{
    'it':['Palette Canvas','Crea una galleria con i tuoi colori','Aggiungi',
      'Almeno uno','Equilibrata','Dominante','Tolleranza','Genera canvas',
      'Analisi delle miniature sul dispositivo','Nessuna opera corrisponde. Aumenta la tolleranza.',
      'Modifica palette','Salva palette','Le tue palette','Tocca un colore per modificarlo',
      'Palette suggerite','Salvata','Analisi non riuscita','Riprova','Colore HEX','Applica','Annulla','Rimuovi'],
    'en':['Palette Canvas','Build a gallery with your own colors','Add',
      'Any color','Balanced','Dominant','Tolerance','Create canvas',
      'Analyzing local images on this device','No artwork matches. Increase tolerance.',
      'Edit palette','Save palette','Your palettes','Tap a color to edit',
      'Suggested palettes','Saved','Analysis failed','Retry','HEX color','Apply','Cancel','Remove'],
    'fr':['Palette Canvas','Créez une galerie avec vos couleurs','Ajouter',
      'Une couleur','Équilibrée','Dominante','Tolérance','Créer le canvas',
      'Analyse des miniatures locales','Aucune œuvre. Augmentez la tolérance.',
      'Modifier','Enregistrer','Vos palettes','Touchez une couleur',
      'Palettes suggérées','Enregistrée','Analyse impossible','Réessayer','Couleur HEX','Appliquer','Annuler','Retirer'],
    'es':['Palette Canvas','Crea una galería con tus colores','Añadir',
      'Cualquier color','Equilibrada','Dominante','Tolerancia','Crear canvas',
      'Analizando miniaturas locales','Sin obras. Aumenta la tolerancia.',
      'Editar paleta','Guardar paleta','Tus paletas','Toca un color',
      'Paletas sugeridas','Guardada','Error de análisis','Reintentar','Color HEX','Aplicar','Cancelar','Eliminar'],
    'de':['Palette Canvas','Gestalte eine Galerie mit deinen Farben','Hinzufügen',
      'Eine Farbe','Ausgewogen','Dominant','Toleranz','Canvas erstellen',
      'Lokale Vorschaubilder werden analysiert','Keine Werke. Toleranz erhöhen.',
      'Palette ändern','Palette speichern','Deine Paletten','Farbe antippen',
      'Vorschläge','Gespeichert','Analyse fehlgeschlagen','Erneut versuchen','HEX-Farbe','Anwenden','Abbrechen','Entfernen'],
    'pt':['Palette Canvas','Cria uma galeria com as tuas cores','Adicionar',
      'Uma cor','Equilibrada','Dominante','Tolerância','Criar canvas',
      'A analisar miniaturas locais','Nenhuma obra. Aumenta a tolerância.',
      'Editar paleta','Guardar paleta','As tuas paletas','Toca numa cor',
      'Sugestões','Guardada','Falha na análise','Tentar novamente','Cor HEX','Aplicar','Cancelar','Remover'],
  };
  String t(int n) => (_copy[ArtDriftLocale.current.value] ?? _copy['en']!)[n];

  @override
  void initState() {
    super.initState();
    _loadSaved();
    if (widget.initialIndex != null) {
      _index = widget.initialIndex;
      _loading = false;
    } else {
      _loadIndex();
    }
  }
  Future<void> _loadSaved() async {
    try {
      final p = await SharedPreferences.getInstance();
      final data = jsonDecode(p.getString(_savedKey) ?? '[]');
      if (!mounted || data is! List) return;
      setState(() {
        for (final item in data.take(12)) {
          if (item is List && item.isNotEmpty && item.length <= 6 &&
              item.every((v) => v is int && v >= 0 && v <= 0xFFFFFF)) {
            _saved.add(List<int>.from(item));
          }
        }
      });
    } catch (_) {}
  }
  Future<void> _save() async {
    final snapshot = List<int>.from(_colors);
    setState(() {
      _saved.removeWhere((p) => jsonEncode(p) == jsonEncode(snapshot));
      _saved.insert(0,snapshot);
      if (_saved.length > 12) _saved.removeLast();
    });
    final p = await SharedPreferences.getInstance();
    await p.setString(_savedKey,jsonEncode(_saved));
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t(15))));
  }
  Future<void> _loadIndex() async {
    setState(() {
      _loading = true;
      _index = null;
      _error = null;
      _done = 0;
      _total = 0;
    });
    try {
      void reportProgress(int done, int total) {
        if (!mounted) return;
        if (done == total || done % 50 == 0) {
          setState(() { _done=done; _total=total; });
        }
      }
      final index = widget.indexLoader == null
          ? await PaletteIndex.build(widget.artworks,
              onProgress: reportProgress)
          : await widget.indexLoader!(widget.artworks, reportProgress);
      if (!mounted) return;
      final applyRequested = _pendingApply;
      setState(() {
        _index = index;
        _loading = false;
        _pendingApply = false;
      });
      if (applyRequested) _apply();
    } catch(e) {
      if (mounted) setState(() {
        _error = '$e';
        _loading = false;
        _pendingApply = false;
      });
    }
  }

  /// Suggested and saved palettes are actions, not merely color previews.
  /// If the first-visit pixel index is still loading, remember the requested
  /// action and open the filtered canvas automatically when it becomes ready.
  void _selectPalette(List<int> colors) {
    setState(() {
      _colors
        ..clear()
        ..addAll(colors);
      _matches = null;
    });
    _apply();
  }

  void _apply() {
    if (_error != null && !_loading) {
      setState(() => _pendingApply = true);
      _loadIndex();
      return;
    }
    if (_loading || _index == null) {
      setState(() => _pendingApply = true);
      return;
    }
    final matches = _index!.match(widget.artworks,_colors,
      mode:_mode,tolerance:_tolerance);
    setState(() {
      _pendingApply = false;
      _matches = matches.map((m)=>m.artwork).toList(growable:false);
    });
  }
  Future<void> _pick(int? position) async {
    final old = position == null ? 0xBD6C54 : _colors[position];
    final hsv = HSVColor.fromColor(Color(0xFF000000 | old));
    var hue=hsv.hue, sat=hsv.saturation, val=hsv.value;
    final hex = TextEditingController();
    final selected = await showDialog<int>(context:context,
      builder:(context)=>StatefulBuilder(builder:(context,update) {
        final c = HSVColor.fromAHSV(1,hue,sat,val).toColor();
        return AlertDialog(
          backgroundColor:const Color(0xFF28232A),
          title:Text(t(18),style:const TextStyle(color:Colors.white)),
          content:SingleChildScrollView(child:Column(mainAxisSize:MainAxisSize.min,children:[
            Container(height:68,decoration:BoxDecoration(
              color:c,borderRadius:BorderRadius.circular(12))),
            for (var k=0;k<3;k++) Slider(
              value:k==0?hue:k==1?sat:val,
              min:0,max:k==0?360:1,activeColor:c,
              onChanged:(v)=>update((){
                if(k==0) hue=v;
                if(k==1) sat=v;
                if(k==2) val=v;
              })),
            TextField(
              controller:hex,maxLength:7,
              style:const TextStyle(color:Colors.white),
              decoration:InputDecoration(
                hintText:(c.toARGB32() & 0xFFFFFF).toRadixString(16).padLeft(6,'0').toUpperCase(),
                hintStyle:const TextStyle(color:Colors.white54),
                prefixText:'#',prefixStyle:const TextStyle(color:Colors.white)),
              onChanged:(raw){
                final value = raw.replaceAll('#','');
                final n = int.tryParse(value,radix:16);
                if(value.length==6 && n!=null) {
                  final color=HSVColor.fromColor(Color(0xFF000000|n));
                  update(() {hue=color.hue;sat=color.saturation;val=color.value;});
                }
              }),
          ])),
          actions:[
            if(position!=null && _colors.length>1)
              TextButton(onPressed:()=>Navigator.pop(context,-1),child:Text(t(21))),
            TextButton(onPressed:()=>Navigator.pop(context),child:Text(t(20))),
            TextButton(onPressed:()=>Navigator.pop(context,c.toARGB32() & 0xFFFFFF),
              child:Text(t(19))),
          ]);
      }));
    hex.dispose();
    if(!mounted || selected==null) return;
    setState((){
      if(selected==-1 && position!=null) _colors.removeAt(position);
      else if(selected>=0 && position==null && _colors.length<6) _colors.add(selected);
      else if(selected>=0 && position!=null) _colors[position]=selected;
    });
  }

  @override
  Widget build(BuildContext context) {
    final artworks=_matches;
    if(artworks!=null && artworks.isNotEmpty) {
      // Changing swatches must not restore a camera whose world mapping
      // belongs to a different artwork playlist.
      final orderedArtworkIdentity = ArtJoyfulPalette.fingerprint(
        artworks.map((a) => a.catalogKey).toList(growable: false));
      final paletteIdentity = [
        _mode.name, _tolerance.toStringAsFixed(5),
        ..._colors.map((c) => c.toRadixString(16).padLeft(6, '0')),
        artworks.length.toString(),
        orderedArtworkIdentity.toRadixString(16),
      ].join('-');
      final cameraKey = 'artdrift.palette.masonry.v1.$paletteIdentity.camera';
      return Scaffold(body:Stack(fit:StackFit.expand,children:[
        InfiniteGallery(
          key: ValueKey(cameraKey),
          artworks:artworks,cameraKey:cameraKey,
          onOpen:(art)=>widget.onOpen(art,artworks),
          onOpenAtRect:(art,rect)=>widget.onOpenAtRect(art,rect,artworks)),
        Positioned(top:0,right:12,child:SafeArea(bottom:false,
          child:Material(color:const Color(0xE8242126),
            borderRadius:BorderRadius.circular(12),
            child:TextButton.icon(
              key:const Key('artdrift-palette-edit'),
              onPressed:()=>setState(()=>_matches=null),
              icon:const Icon(Icons.palette_outlined,color:Colors.amberAccent),
              label:Text(t(10)+' · '+artworks.length.toString(),
                style:const TextStyle(color:Colors.white)))))),
      ]));
    }
    return Scaffold(
      backgroundColor:const Color(0xFF17171D),
      appBar:AppBar(title:Text(t(0),style:const TextStyle(fontFamily:'serif')),
        backgroundColor:const Color(0xFF242026)),
      bottomNavigationBar:SafeArea(top:false,child:Padding(
        padding:const EdgeInsets.fromLTRB(18,9,18,14),
        child:FilledButton.icon(
          key:const Key('artdrift-palette-create'),
          onPressed: _pendingApply ? null : _apply,
          icon:Icon(_loading ? Icons.hourglass_top : Icons.auto_awesome),
          label:Text(_pendingApply
              ? '${t(8)} · $_done/$_total'
              : t(7)),
        ),
      )),
      body:SafeArea(child:ListView(padding:const EdgeInsets.all(18),children:[
        Text(t(1),style:const TextStyle(
          color:Color(0xFFD8B891),fontSize:20,fontFamily:'serif')),
        const SizedBox(height:16),
        Wrap(spacing:10,runSpacing:10,children:[
          for(var i=0;i<_colors.length;i++)
            InkWell(key:ValueKey('palette-color-'+i.toString()),
              onTap:()=>_pick(i),
              child:Container(width:65,height:65,decoration:BoxDecoration(
                color:Color(0xFF000000|_colors[i]),
                borderRadius:BorderRadius.circular(12),
                border:Border.all(color:Colors.white30,width:1.5)))),
          if(_colors.length<6)
            OutlinedButton.icon(onPressed:()=>_pick(null),
              icon:const Icon(Icons.add),label:Text(t(2))),
        ]),
        const SizedBox(height:7),
        Text(t(13),style:const TextStyle(color:Colors.white60,fontSize:12)),
        const SizedBox(height:23),
        Text(t(14).toUpperCase(),style:const TextStyle(color:Color(0xFFE4BF91))),
        const SizedBox(height:9),
        for(var i=0;i<_presets.length;i++) Padding(
          padding:const EdgeInsets.only(bottom:7),
          child:InkWell(
            key: ValueKey('artdrift-palette-preset-$i'),
            onTap:()=>_selectPalette(_presets[i]),
            child:Row(children:[
              for(final c in _presets[i])
                Expanded(child:Container(height:30,color:Color(0xFF000000|c))),
              const SizedBox(width:10),
              const Icon(Icons.chevron_right,color:Colors.white54),
            ]))),
        const SizedBox(height:18),
        SegmentedButton<PaletteMatchMode>(
          showSelectedIcon:false,
          segments:[
            ButtonSegment(value:PaletteMatchMode.any,label:Text(t(3))),
            ButtonSegment(value:PaletteMatchMode.balanced,label:Text(t(4))),
            ButtonSegment(value:PaletteMatchMode.dominant,label:Text(t(5))),
          ],selected:{_mode},onSelectionChanged:(v)=>setState(()=>_mode=v.first)),
        const SizedBox(height:18),
        Row(children:[
          Expanded(child:Text(t(6),style:const TextStyle(color:Colors.white))),
          Text((100*_tolerance).round().toString()+'%',
            style:const TextStyle(color:Color(0xFFEACD9D))),
        ]),
        Slider(value:_tolerance,onChanged:(v)=>setState(()=>_tolerance=v),
          activeColor:const Color(0xFFDAB687)),
        if(_saved.isNotEmpty)...[
          Text(t(12),style:const TextStyle(color:Color(0xFFE4BF91))),
          const SizedBox(height:9),
          SizedBox(height:50,child:ListView(scrollDirection:Axis.horizontal,children:[
            for(var i=0;i<_saved.length;i++) InkWell(
              key: ValueKey('artdrift-palette-saved-$i'),
              onTap:()=>_selectPalette(_saved[i]),
              child:Padding(padding:const EdgeInsets.only(right:10),
                child:Row(children:[
                  for(final c in _saved[i])
                    Container(width:18,height:36,color:Color(0xFF000000|c)),
                ]))),
          ])),
        ],
        OutlinedButton.icon(onPressed:_save,
          icon:const Icon(Icons.bookmark_border),label:Text(t(11))),
        if(_loading)...[
          const SizedBox(height:12),
          LinearProgressIndicator(value:_total>0?_done/_total:null),
          const SizedBox(height:8),
          Text(t(8)+' · '+_done.toString()+'/'+_total.toString(),
            style:const TextStyle(color:Colors.white70,fontSize:12)),
        ],
        if(_error!=null)...[
          Text(t(16)+': '+_error!,style:const TextStyle(color:Colors.redAccent)),
          TextButton(onPressed:_loadIndex,child:Text(t(17))),
        ],
        if(artworks!=null && artworks.isEmpty) Padding(
          padding:const EdgeInsets.all(16),
          child:Text(t(9),style:const TextStyle(color:Colors.white70))),
        const SizedBox(height:26),
      ])));
  }
}
