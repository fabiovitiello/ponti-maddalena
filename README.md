# Ponti Palau – Santo Stefano – La Maddalena, in 3D

Due ponti **immaginari** che collegano La Maddalena alla Sardegna passando per l'isola di Santo Stefano, ricostruiti in 3D con Blender su terreno, edifici e colori reali.

![Panoramica](docs/panoramica.png)

## Guardalo subito, senza programmi

- **[Apri il modello nel browser](https://fabiovitiello.github.io/ponti-maddalena/)**
- oppure **[scarica il file HTML](https://github.com/fabiovitiello/ponti-maddalena/releases/latest/download/ponti_maddalena.html)** (15 MB) e aprilo con un doppio clic: funziona anche senza internet

Puoi girare attorno ai ponti, scegliere le viste pronte o percorrere tutto il tragitto in auto.

## I due ponti

| | Palau est – Santo Stefano | Santo Stefano – Punta Chiara |
|---|---|---|
| | ![](docs/ponte_palau.png) | ![](docs/ponte_punta_chiara.png) |
| Tipo | strallato, due torri a Y rovesciata | ad arco, con pendini incrociati |
| Lunghezza | 1.619 m | 895 m |
| Campata centrale | 520 m | 240 m |
| Impalcato sul mare | circa 38 m al centro | circa 18 m al centro |
| Larghezza | 18 m | 14 m |
| Carreggiata | 2 corsie, 2 piste per bici e pedoni | 2 corsie, 2 piste per bici e pedoni |

Sull'isola di Santo Stefano li unisce una strada di circa 1,9 km che segue in gran parte le piste esistenti. Il traghetto Palau – La Maddalena passa a ovest di Santo Stefano e non incrocia nessuno dei due ponti.

| Dal mare | In auto |
|---|---|
| ![](docs/dal_mare.png) | ![](docs/in_auto.png) |
| **Verso La Maddalena** | **Dall'alto** |
| ![](docs/verso_maddalena.png) | ![](docs/dall_alto.png) |

## Che cosa è reale e che cosa no

- **Reali:** posizione di coste, strade ed edifici (OpenStreetMap), colori di terreno, tetti e fondali bassi (ortofoto 2022 della Regione Sardegna), quote del terreno (Copernicus, passo 30 m).
- **Stimati:** altezze degli edifici e colori delle facciate.
- **Ritoccati:** il mare al largo ha un colore uniforme, per togliere i riflessi del sole dalle foto. Oltre l'area coperta dalle foto la macchia è ripetuta.
- **Inventati:** i ponti, il raccordo stradale, le auto e le barche. È uno studio visivo, **non un progetto di ingegneria**: nessun calcolo strutturale, geologico o ambientale. L'arcipelago è Parco Nazionale.

## File

Nella pagina [Releases](../../releases/latest): `ponti_maddalena.html`, `ponti_maddalena.blend` (Blender 5.0, immagini incluse) e `ponti_maddalena.glb`.

## Rigenerare

```bash
pip install requests numpy scipy pillow tifffile imagecodecs shapely pyproj
python scripts/scarica.py                                  # dati aperti in data/
python scripts/prepara.py                                  # geometria e foto in output/
blender -b -P scripts/blender_scena.py -- glb              # modello per il web
python scripts/crea_html.py                                # docs/ponti_maddalena.html
blender -b -P scripts/blender_scena.py -- scena            # file .blend
blender -b -P scripts/blender_scena.py -- vista panoramica # immagine
```

## Licenze e fonti

Codice: MIT. Il modello deriva da dati aperti, da citare se lo riusi:
- Ortofoto della fascia costiera 2022 © Regione Autonoma della Sardegna, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0), elaborata
- © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright)
- Copernicus DEM GLO-30: © DLR e.V. 2010-2014 e © Airbus Defence and Space GmbH 2014-2018, fornito nell'ambito di COPERNICUS dall'Unione Europea e dall'ESA; tutti i diritti riservati
- [three.js](https://threejs.org) r147, MIT
