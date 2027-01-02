# German translations of the app texts: English text (as written in the code) -> German.
# Backend/translations/check.py lists missing ones. Keep the {fields} and the **bold** marks of the English text.
TEXTS = {
    'Custom Gcode':
        'Eigener G-Code',
    'G-Code':
        'G-Code',
    'One line of free G-code, **sent to the machine unchanged**, e.g. G4 P1000 to wait or PAUSE to stop until RESUME. **Not shown in the visualization** and not moved by shift or rotate.':
        'Eine Zeile freier G-Code, **unverändert an die Maschine gesendet**, z. B. G4 P1000 zum Warten oder PAUSE zum Anhalten bis RESUME. **Wird in der Ansicht nicht gezeigt** und beim Verschieben oder Drehen nicht mitbewegt.',
    'G-Code: the command line exactly as Klipper should receive it, e.g. G4 P1000 or a macro call with parameters.':
        'G-Code: die Befehlszeile genau so, wie Klipper sie bekommen soll, z. B. G4 P1000 oder ein Makroaufruf mit Parametern.',
    'Custom: {command}':
        'Eigener: {command}',
    'Drill Hole':
        'Bohrung',
    'X Position':
        'X-Position',
    'Y Position':
        'Y-Position',
    'Z Position':
        'Z-Position',
    'Stock in Z':
        'Material in Z',
    'Drills a hole at one position, pecking in passes of Step Z and retracting to the approach height after each peck.':
        'Bohrt ein Loch an einer Position, in Schritten der Zustellung Z mit Rückzug auf die Anfahrhöhe nach jedem Schritt (Spanbrechen).',
    'Position of the hole center.':
        'Position der Lochmitte.',
    'Mill Arc':
        'Bogen fräsen',
    'X Start Position':
        'X-Startposition',
    'Y Start Position':
        'Y-Startposition',
    'X End Position':
        'X-Endposition',
    'Y End Position':
        'Y-Endposition',
    'Radius':
        'Radius',
    'Stock in XY':
        'Material in XY',
    'Overtravel at Start':
        'Überlauf am Start',
    'Overtravel at End':
        'Überlauf am Ende',
    'Finishing Allowance':
        'Schlichtaufmaß',
    'Finishing Passes':
        'Schlichtdurchgänge',
    'Mills along an arc, e.g. a **corner radius on the outside** of a rectangle. The arc Start → End is the finished wall, it turns clockwise around the part with its center on the right, the material (Stock in XY wide) **lies on its left side** like in Mill Line. The overtravel continues the wall straight along the tangent before Start and after End. The tool comes in and leaves along the tangents of the arc, **the material beyond the arc ends and the overtravel must be removed already** (the sides of the rectangle).':
        'Fräst entlang eines Bogens, z. B. einen **Eckenradius außen** an einem Rechteck. Der Bogen Start → Ende ist die fertige Wand, er dreht im Uhrzeigersinn um das Teil mit dem Mittelpunkt rechts, das Material (Material in XY breit) **liegt links davon** wie bei Linie fräsen. Der Überlauf verlängert die Wand gerade entlang der Tangente vor Start und nach Ende. Das Werkzeug fährt entlang der Tangenten des Bogens ein und aus, **das Material jenseits der Bogenenden und des Überlaufs muss schon entfernt sein** (die Seiten des Rechtecks).',
    'Start of the arc on the finished wall, for a corner where it touches the first side. **The material to remove lies to the left of the direction Start → End.**':
        'Start des Bogens an der fertigen Wand, bei einer Ecke dort, wo er die erste Seite berührt. **Das zu entfernende Material liegt links der Richtung Start → Ende.**',
    'End of the arc on the finished wall, for a corner where it touches the second side.':
        'Ende des Bogens an der fertigen Wand, bei einer Ecke dort, wo er die zweite Seite berührt.',
    'Overtravel at Start: length of a straight wall along the tangent **before Start**, milled with the arc in every pass. 0: the wall starts at Start.':
        'Überlauf am Start: Länge einer geraden Wand entlang der Tangente **vor Start**, in jedem Durchgang mit dem Bogen gefräst. 0: die Wand beginnt bei Start.',
    'Overtravel at End: length of a straight wall along the tangent **after End**, milled with the arc in every pass. 0: the wall ends at End.':
        'Überlauf am Ende: Länge einer geraden Wand entlang der Tangente **nach Ende**, in jedem Durchgang mit dem Bogen gefräst. 0: die Wand endet bei Ende.',
    'Radius: radius of the finished arc. Its center lies on the right of Start → End, the arc is at most a half circle. **Must be at least half the distance between Start and End.**':
        'Radius: Radius des fertigen Bogens. Sein Mittelpunkt liegt rechts von Start → Ende, der Bogen ist höchstens ein Halbkreis. **Muss mindestens der halbe Abstand zwischen Start und Ende sein.**',
    'Stock in XY: width of the material **left of the arc** that gets removed, measured from the arc outwards. It is removed in equal side steps. For a corner the material is thickest in the middle of the arc.':
        'Material in XY: Breite des Materials **links vom Bogen**, das entfernt wird, vom Bogen nach außen gemessen. Es wird in gleichen seitlichen Zustellungen abgetragen. Bei einer Ecke ist das Material in der Mitte des Bogens am dicksten.',
    'the corner of the tangents lies {distance} from the arc.':
        'die Ecke der Tangenten liegt {distance} vom Bogen entfernt.',
    'Stock in XY ({value}) must be at least 0.1.':
        'Material in XY ({value}) muss mindestens 0.1 sein.',
    '{parameter} ({value}) must not be negative.':
        '{parameter} ({value}) darf nicht negativ sein.',
    'Start and End are the same point.':
        'Start und Ende sind derselbe Punkt.',
    'Radius ({radius}) is smaller than half the distance between Start and End ({half}).':
        'Radius ({radius}) ist kleiner als der halbe Abstand zwischen Start und Ende ({half}).',
    'Circular Pocket':
        'Kreistasche',
    'X Middle Position':
        'X-Mittelpunkt',
    'Y Middle Position':
        'Y-Mittelpunkt',
    'Helix Ratio':
        'Helix-Verhältnis',
    'Mills a round pocket: plunges in a helix at the center, then spirals outwards to the diameter.':
        'Fräst eine runde Tasche: taucht in einer Helix in der Mitte ein und fräst dann spiralförmig nach außen bis zum Durchmesser.',
    'Center of the pocket.':
        'Mittelpunkt der Tasche.',
    'Diameter: diameter of the finished pocket. **Must be larger than 2 × (helix radius + tool radius).**':
        'Durchmesser: Durchmesser der fertigen Tasche. **Muss größer sein als 2 × (Helixradius + Werkzeugradius).**',
    'Helix Ratio: radius of the helix entry as a fraction of the tool radius (helix radius = tool radius × ratio). Larger values plunge more gently but need a larger pocket. **Above 0 and at most 1**, a larger helix leaves a post in the middle.':
        'Helix-Verhältnis: Radius der Helix beim Eintauchen als Anteil des Werkzeugradius (Helixradius = Werkzeugradius × Verhältnis). Größere Werte tauchen sanfter ein, brauchen aber eine größere Tasche. **Größer als 0 und höchstens 1**, eine größere Helix lässt in der Mitte einen Zapfen stehen.',
    'Diameter / 2 ({radius}) must be at least 0.1 larger than helix radius + tool radius + Finishing Allowance ({inside}), the diameter at least {minimum}.':
        'Durchmesser / 2 ({radius}) muss mindestens 0.1 größer sein als Helixradius + Werkzeugradius + Schlichtaufmaß ({inside}), der Durchmesser also mindestens {minimum}.',
    'Circular Stem':
        'Kreiszapfen',
    'Stem Diameter':
        'Zapfendurchmesser',
    'Mills around a round stem so that it remains standing. The material is removed in a ring Stock in XY wide around the stem.':
        'Fräst um einen runden Zapfen herum, sodass er stehen bleibt. Das Material wird in einem Ring von der Breite Material in XY um den Zapfen entfernt.',
    'Center of the stem.':
        'Mittelpunkt des Zapfens.',
    'Stem Diameter: diameter of the finished stem.':
        'Zapfendurchmesser: Durchmesser des fertigen Zapfens.',
    'Stock in XY: width of the ring around the stem that gets removed, **measured from the stem outwards**.':
        'Material in XY: Breite des Rings um den Zapfen, der entfernt wird, **vom Zapfen nach außen gemessen**.',
    'Face Surface':
        'Planfräsen',
    'Width':
        'Breite',
    'Finish Last Layer':
        'Letzte Lage schlichten',
    'Faces a rectangular surface flat. The line Start → End is one edge, the surface **extends Width to its left** (seen in the direction Start → End). Each layer enters from outside at the corner left of Start and **spirals clockwise from the edges to the middle**, so the material is always on the right of the tool (climb milling) and it does not lift within a layer. **It enters from outside and reaches past the edges, so the surface must be open on all sides** (e.g. the top of the stock). Like the other cycles it takes **as few layers as the Step Z of the tool allows**, and the rings are as far apart as the cutting cross-section allows at that depth, **at most 70 % of the tool diameter**. The outer ring takes no more, even on a surface as big as the stock, so its tool center can run outside the edges.':
        'Fräst eine rechteckige Fläche plan. Die Linie Start → Ende ist eine Kante, die Fläche **reicht um die Breite nach links** (in Richtung Start → Ende gesehen). Jede Lage fährt von außen an der Ecke links von Start ein und **fräst spiralförmig im Uhrzeigersinn von den Kanten zur Mitte**, so liegt das Material immer rechts vom Werkzeug (Gleichlauf) und es hebt innerhalb einer Lage nicht ab. **Es fährt von außen ein und über die Kanten hinaus, die Fläche muss also auf allen Seiten offen sein** (z. B. die Oberseite des Rohteils). Wie die anderen Zyklen nimmt es **so wenige Lagen, wie die Zustellung Z des Werkzeugs erlaubt**, und die Ringe liegen so weit auseinander, wie der Spanungsquerschnitt in dieser Tiefe erlaubt, **höchstens 70 % des Werkzeugdurchmessers**. Der äußere Ring nimmt nicht mehr, auch auf einer Fläche so groß wie das Rohteil, daher kann seine Werkzeugmitte außerhalb der Kanten laufen.',
    'First corner of the surface, on the edge Start → End.':
        'Erste Ecke der Fläche, auf der Kante Start → Ende.',
    'Second corner of the surface, on the edge Start → End.':
        'Zweite Ecke der Fläche, auf der Kante Start → Ende.',
    'Width: size of the surface perpendicular to Start → End, it lies **to the left of the direction Start → End**.':
        'Breite: Größe der Fläche quer zu Start → Ende, sie liegt **links der Richtung Start → Ende**.',
    'Finish Last Layer: **On mills the last layer (the finished surface) with the finishing feed** of the tool, slower but cleaner. Off mills every layer with the normal feed.':
        'Letzte Lage schlichten: **Ein fräst die letzte Lage (die fertige Fläche) mit dem Schlichtvorschub** des Werkzeugs, langsamer, aber sauberer. Aus fräst jede Lage mit dem normalen Vorschub.',
    'Start → End ({length}) and Width ({width}) must be at least 0.1.':
        'Start → Ende ({length}) und Breite ({width}) müssen mindestens 0.1 sein.',
    'Mill Line':
        'Linie fräsen',
    'Faces away material along a line. The line Start → End is the finished wall, the material (Stock in XY wide) **lies on its left side**, seen in the direction Start → End. **The floor can slope** from Z Position at Start to Z End Position at End.':
        'Fräst Material entlang einer Linie ab. Die Linie Start → Ende ist die fertige Wand, das Material (Material in XY breit) **liegt links davon**, in Richtung Start → Ende gesehen. **Der Boden kann schräg sein**, von der Z-Position am Start zur Z-Endposition am Ende.',
    'Start point of the finished wall. **The material to remove lies to the left of the direction Start → End.**':
        'Startpunkt der fertigen Wand. **Das zu entfernende Material liegt links der Richtung Start → Ende.**',
    'End point of the finished wall.':
        'Endpunkt der fertigen Wand.',
    'Stock in XY: width of the material **left of the line** that gets removed, measured perpendicular to the line. It is removed in equal side steps.':
        'Material in XY: Breite des Materials **links der Linie**, das entfernt wird, senkrecht zur Linie gemessen. Es wird in gleichen seitlichen Zustellungen abgetragen.',
    'Open Rect Pocket':
        'Offene Rechtecktasche',
    'Mills a pocket that is open on one side. The line Start → End is the closed side wall, the pocket **extends Stock in XY to its left** (seen in the direction Start → End) and is limited by the perpendicular lines through Start and End.':
        'Fräst eine Tasche, die auf einer Seite offen ist. Die Linie Start → Ende ist die geschlossene Seitenwand, die Tasche **reicht um Material in XY nach links** (in Richtung Start → Ende gesehen) und wird von den Senkrechten durch Start und Ende begrenzt.',
    'First corner of the pocket, on the closed side wall.':
        'Erste Ecke der Tasche, an der geschlossenen Seitenwand.',
    'Second corner of the pocket, on the closed side wall.':
        'Zweite Ecke der Tasche, an der geschlossenen Seitenwand.',
    'Corner Radius: radius of the two inner corners at Start and End. **Must be at least 1 mm larger than the tool radius, and Start → End must be at least 2 × Corner Radius long.**':
        'Eckenradius: Radius der beiden inneren Ecken bei Start und Ende. **Muss mindestens 1 mm größer sein als der Werkzeugradius, und Start → Ende muss mindestens 2 × Eckenradius lang sein.**',
    'Stock in XY: depth of the pocket away from the wall, measured perpendicular to Start → End.':
        'Material in XY: Tiefe der Tasche von der Wand weg, senkrecht zu Start → Ende gemessen.',
    'Corner Radius ({radius}) must be at least 1 larger than the tool radius ({tool}).':
        'Eckenradius ({radius}) muss mindestens 1 größer sein als der Werkzeugradius ({tool}).',
    'Corner Radius ({radius}) must be larger than the tool radius + Finishing Allowance ({sum}).':
        'Eckenradius ({radius}) muss größer sein als Werkzeugradius + Schlichtaufmaß ({sum}).',
    'Start → End ({length}) must be at least 2 × Corner Radius ({minimum}) long.':
        'Start → Ende ({length}) muss mindestens 2 × Eckenradius ({minimum}) lang sein.',
    'Polygon Pocket':
        'Polygontasche',
    'Corners':
        'Ecken',
    'Rotation':
        'Drehung',
    'Incircle Diameter':
        'Inkreisdurchmesser',
    'Mills a regular polygon pocket with the first corner at the Rotation angle from X+. First clears the incircle like a circular pocket, then mills out the corners with smaller and smaller arcs.':
        'Fräst eine regelmäßige Polygontasche mit der ersten Ecke im Drehwinkel von X+. Räumt zuerst den Inkreis wie eine Kreistasche aus und fräst dann die Ecken mit immer kleineren Bögen aus.',
    'Corner Radius: radius of the finished corners. **0 leaves the radius of the tool**, else it must be at least the tool radius and at most half the Incircle Diameter. **A radius clearly larger than the tool is easier on it**, in a corner as small as the tool more of the cutter is engaged.':
        'Eckenradius: Radius der fertigen Ecken. **0 lässt den Radius des Werkzeugs stehen**, sonst muss er mindestens der Werkzeugradius und höchstens der halbe Inkreisdurchmesser sein. **Ein deutlich größerer Radius als der des Werkzeugs schont es**, in einer Ecke so klein wie das Werkzeug ist mehr vom Fräser im Eingriff.',
    'Corner Radius ({radius}) must be 0 (the radius of the tool) or at least the tool radius ({tool}).':
        'Eckenradius ({radius}) muss 0 (der Radius des Werkzeugs) oder mindestens der Werkzeugradius ({tool}) sein.',
    'Corner Radius ({radius}) must be at most Incircle Diameter / 2 ({maximum}).':
        'Eckenradius ({radius}) darf höchstens Inkreisdurchmesser / 2 ({maximum}) sein.',
    'Corner Radius ({radius}) must not be negative.':
        'Eckenradius ({radius}) darf nicht negativ sein.',
    'Center of the polygon.':
        'Mittelpunkt des Polygons.',
    'Corners: number of corners, **at least 3**. With Rotation 0 the first corner is in X+: 6 has its flats parallel to X, 4 is a diamond.':
        'Ecken: Anzahl der Ecken, **mindestens 3**. Mit Drehung 0 liegt die erste Ecke in X+: bei 6 sind die Schlüsselflächen parallel zu X, 4 ist eine Raute.',
    'Rotation: angle of the first corner in degrees from X+, **counterclockwise**. E.g. 45 turns a square with 4 corners so that its sides are parallel to X and Y.':
        'Drehung: Winkel der ersten Ecke in Grad von X+, **gegen den Uhrzeigersinn**. Z. B. dreht 45 ein Quadrat mit 4 Ecken so, dass seine Seiten parallel zu X und Y sind.',
    'Incircle Diameter: diameter of the circle touching all flats. For an even number of corners this is the **width across flats**, e.g. 13 for an M8 nut.':
        'Inkreisdurchmesser: Durchmesser des Kreises, der alle Seiten berührt. Bei einer geraden Anzahl Ecken ist das die **Schlüsselweite**, z. B. 13 für eine M8-Mutter.',
    'Helix Ratio: radius of the helix entry of the circular pocket that clears the center, as a fraction of the tool radius (helix radius = tool radius × ratio). **The Incircle Diameter must be at least 2 × (helix radius + tool radius) + 0.2.** **Above 0 and at most 1**, a larger helix leaves a post in the middle.':
        'Helix-Verhältnis: Radius der Helix beim Eintauchen der Kreistasche, die die Mitte ausräumt, als Anteil des Werkzeugradius (Helixradius = Werkzeugradius × Verhältnis). **Der Inkreisdurchmesser muss mindestens 2 × (Helixradius + Werkzeugradius) + 0.2 sein.** **Größer als 0 und höchstens 1**, eine größere Helix lässt in der Mitte einen Zapfen stehen.',
    'Corners ({count}) must be at least 3.':
        'Ecken ({count}) müssen mindestens 3 sein.',
    'Incircle Diameter / 2 ({radius}) must be at least 0.1 larger than helix radius + tool radius + Finishing Allowance ({inside}), the Incircle Diameter at least {minimum}. A smaller Helix Ratio needs less room.':
        'Inkreisdurchmesser / 2 ({radius}) muss mindestens 0.1 größer sein als Helixradius + Werkzeugradius + Schlichtaufmaß ({inside}), der Inkreisdurchmesser also mindestens {minimum}. Ein kleineres Helix-Verhältnis braucht weniger Platz.',
    'Mill Profile':
        'Kontur fräsen',
    'Path':
        'Pfad',
    'Material on the Right':
        'Material rechts',
    'Offset':
        'Versatz',
    'Return along Path':
        'Rückweg entlang Pfad',
    'Free beyond Stock':
        'Frei hinter Material',
    'Mills along a path of G1, G2 and G3 lines, the finished wall follows the path at the Offset. The material (Stock in XY wide) lies **on the left of the path**, or on the right with "Material on the Right". A closed path is entered on a ramp and cut in rings. **Where the tool does not fit (a notch or gap narrower than the tool), it passes by and leaves that material.** **The CAM calculates the toolpath with the tool of the last Tool Change before it.**':
        'Fräst entlang eines Pfads aus G1-, G2- und G3-Zeilen, die fertige Wand folgt dem Pfad im Abstand Versatz. Das Material (Material in XY breit) liegt **links vom Pfad**, oder rechts mit "Material rechts". Ein geschlossener Pfad wird über eine Rampe angefahren und in Ringen gefräst. **Wo das Werkzeug nicht hineinpasst (eine Kerbe oder Lücke schmaler als das Werkzeug), fährt es vorbei und lässt das Material stehen.** **Das CAM berechnet die Werkzeugbahn mit dem Werkzeug des letzten Werkzeugwechsels davor.**',
    'Material on the Right: the material to remove lies **on the right of the path**, seen in its direction. Off: on the left. With a clockwise spindle **Off is climb milling, On conventional milling**. "Reverse" beside Path switches it and turns the path around, so the same side is milled.':
        'Material rechts: das zu entfernende Material liegt **rechts vom Pfad**, in seiner Richtung gesehen. Aus: links. Dreht die Spindel im Uhrzeigersinn, ist **Aus Gleichlauffräsen, An Gegenlauffräsen**. "Umkehren" neben Pfad schaltet es um und dreht den Pfad um, es wird also dieselbe Seite gefräst.',
    'Offset: distance from the path to the finished wall, **towards the material**. 0 mills the wall exactly on the path, a positive value leaves material for a later pass, a negative value (down to minus the tool radius) cuts beyond the path.':
        'Versatz: Abstand vom Pfad zur fertigen Wand, **zum Material hin**. 0 fräst die Wand genau auf dem Pfad, ein positiver Wert lässt Material für einen späteren Durchgang stehen, ein negativer Wert (bis minus Werkzeugradius) schneidet über den Pfad hinaus.',
    'Stock in XY: width of the material beside the path that gets removed, measured from the finished wall. It is removed in equal side steps, the last one at the wall. **On a closed path at least the tool diameter, unless "Free beyond Stock" is on.** On the inside a large value clears the whole pocket.':
        'Material in XY: Breite des Materials neben dem Pfad, das entfernt wird, von der fertigen Wand gemessen. Es wird in gleichen seitlichen Zustellungen abgetragen, die letzte an der Wand. **Bei einem geschlossenen Pfad mindestens der Werkzeugdurchmesser, außer "Frei hinter Material" ist an.** Innen räumt ein großer Wert die ganze Tasche aus.',
    'Return along Path: after each pass the tool lifts {lift} mm, moves {away} mm away from the wall and goes back along the path to its start, over the material it has just cut. Shorter than going around above the part. **A closed path needs no return, there it has no effect.** Off: it goes up to the approach height after each pass and back from there.':
        'Rückweg entlang Pfad: nach jedem Durchgang hebt das Werkzeug {lift} mm ab, fährt {away} mm von der Wand weg und entlang des Pfads zurück zu seinem Start, über das eben gefräste Material. Kürzer als oben um das Teil herum. **Ein geschlossener Pfad braucht keinen Rückweg, dort hat es keine Wirkung.** Aus: es fährt nach jedem Durchgang auf die Anfahrhöhe und von dort zurück.',
    'Free beyond Stock: **only for a closed path**. On: there is no material beyond Stock in XY (e.g. a pocket that is already roughed), so the tool takes the full depth steps. Off: the material is solid, the tool cuts with its full width and takes smaller depth steps, like Mill Slot.':
        'Frei hinter Material: **nur für einen geschlossenen Pfad**. Ein: hinter Material in XY ist kein Material (z. B. eine schon geschruppte Tasche), das Werkzeug nimmt die volle Zustellung in Z. Aus: das Material ist massiv, das Werkzeug schneidet mit voller Breite und nimmt kleinere Zustellungen in Z, wie Nut fräsen.',
    'On: material right':
        'Ein: Material rechts',
    'Off: material left':
        'Aus: Material links',
    'pass':
        'Durchgang',
    'On: back along the path':
        'Ein: zurück entlang Pfad',
    'Off: back over the top':
        'Aus: zurück über oben',
    'solid':
        'massiv',
    'free':
        'frei',
    'On: full depth steps':
        'Ein: volle Zustellung',
    'Off: smaller steps':
        'Aus: kleinere Zustellung',
    'Start':
        'Start',
    'Center':
        'Mitte',
    'Return along Path: {error} Switch it off to return at the approach height.':
        'Rückweg entlang Pfad: {error} Schalte es aus, um auf der Anfahrhöhe zurückzufahren.',
    "There is no room for the tool to go down beside the material: the path {distance} away from it doesn't fit ({error}) Reduce Stock in XY.":
        'Neben dem Material ist kein Platz, um das Werkzeug abzusenken: der Pfad im Abstand {distance} passt nicht ({error}) Verringere Material in XY.',
    'Offset ({offset}) must be at least minus the tool radius (-{radius}).':
        'Versatz ({offset}) muss mindestens minus Werkzeugradius sein (-{radius}).',
    'Rect Pocket':
        'Rechtecktasche',
    'Mills a closed rectangular pocket with rounded corners. The line Start → End is one side wall, the pocket **extends Width to its left** (seen in the direction Start → End). Each pass plunges in a helix at the center, spirals out to the full width, clears the long side with half circles, then the corners and the contour.':
        'Fräst eine geschlossene rechteckige Tasche mit runden Ecken. Die Linie Start → Ende ist eine Seitenwand, die Tasche **reicht um die Breite nach links** (in Richtung Start → Ende gesehen). Jeder Durchgang taucht in einer Helix in der Mitte ein, fräst spiralförmig bis zur vollen Breite, räumt die lange Seite mit Halbkreisen aus, dann die Ecken und die Kontur.',
    'First corner of the pocket, on the side wall Start → End.':
        'Erste Ecke der Tasche, an der Seitenwand Start → Ende.',
    'Second corner of the pocket, on the side wall Start → End.':
        'Zweite Ecke der Tasche, an der Seitenwand Start → Ende.',
    'Width: size of the pocket perpendicular to Start → End, it lies **to the left of the direction Start → End**.':
        'Breite: Größe der Tasche quer zu Start → Ende, sie liegt **links der Richtung Start → Ende**.',
    'Corner Radius: radius of all four corners. **Must be at least 1 mm larger than the tool radius, and Start → End and Width must be at least 2 × Corner Radius.**':
        'Eckenradius: Radius aller vier Ecken. **Muss mindestens 1 mm größer sein als der Werkzeugradius, und Start → Ende und Breite müssen mindestens 2 × Eckenradius sein.**',
    'Helix Ratio: radius of the helix entry at the center as a fraction of the tool radius (helix radius = tool radius × ratio). **The shorter side must be at least 2 × (helix radius + tool radius) + 0.2.** **Above 0 and at most 1**, a larger helix leaves a post in the middle.':
        'Helix-Verhältnis: Radius der Helix beim Eintauchen in der Mitte als Anteil des Werkzeugradius (Helixradius = Werkzeugradius × Verhältnis). **Die kürzere Seite muss mindestens 2 × (Helixradius + Werkzeugradius) + 0.2 sein.** **Größer als 0 und höchstens 1**, eine größere Helix lässt in der Mitte einen Zapfen stehen.',
    'Start → End ({length}) and Width ({width}) must be at least 2 × Corner Radius ({minimum}).':
        'Start → Ende ({length}) und Breite ({width}) müssen mindestens 2 × Eckenradius ({minimum}) sein.',
    "The helix (radius {radius}) doesn't fit, the shorter side must be at least {minimum} long (with the Finishing Allowance).":
        'Die Helix (Radius {radius}) passt nicht, die kürzere Seite muss mindestens {minimum} lang sein (mit dem Schlichtaufmaß).',
    'Mill Slot':
        'Nut fräsen',
    'Mills a slot **as wide as the tool**, with the tool center moving from Start to End. Each pass plunges at Start, or before it by the overtravel, which lengthens the slot along its line. The step down is limited further because the full tool width cuts. **The floor can slope** from Z Position at Start to Z End Position at End.':
        'Fräst eine Nut **so breit wie das Werkzeug**, die Werkzeugmitte fährt von Start nach Ende. Jeder Durchgang taucht bei Start ein, oder um den Überlauf davor, der die Nut entlang ihrer Linie verlängert. Die Zustellung in Z ist kleiner, weil das Werkzeug mit voller Breite schneidet. **Der Boden kann schräg sein**, von der Z-Position am Start zur Z-Endposition am Ende.',
    'Start of the slot (tool center). **The tool plunges here on every pass**, before it with an overtravel at Start.':
        'Start der Nut (Werkzeugmitte). **Hier taucht das Werkzeug in jedem Durchgang ein**, mit einem Überlauf am Start davor.',
    'End of the slot (tool center).':
        'Ende der Nut (Werkzeugmitte).',
    'Grid Pattern':
        'Rastermuster',
    'Grid':
        'Raster',
    'Count in X':
        'Anzahl in X',
    'Count in Y':
        'Anzahl in Y',
    'Spacing in X':
        'Abstand in X',
    'Spacing in Y':
        'Abstand in Y',
    'Repeats the cycles in it (indented below it in the list) in a rectangular grid. **They are the first copy**, the others follow in the positive direction of X and Y (negative spacing: the other way). **Each cycle mills all its copies before the next one starts.**':
        'Wiederholt die Zyklen darin (in der Liste eingerückt darunter) in einem rechteckigen Raster. **Sie sind die erste Kopie**, die anderen folgen in positiver Richtung von X und Y (negativer Abstand: in die andere Richtung). **Jeder Zyklus fräst alle seine Kopien, bevor der nächste beginnt.**',
    'Count in X: number of copies in X, **at least 1**.':
        'Anzahl in X: Anzahl der Kopien in X, **mindestens 1**.',
    'Count in Y: number of copies in Y, **at least 1**.':
        'Anzahl in Y: Anzahl der Kopien in Y, **mindestens 1**.',
    'Spacing in X: distance from one copy to the next, measured between the same points of the copies. Negative goes in the other direction.':
        'Abstand in X: Abstand von einer Kopie zur nächsten, zwischen den gleichen Punkten der Kopien gemessen. Negativ geht in die andere Richtung.',
    'Spacing in Y: distance from one copy to the next, measured between the same points of the copies. Negative goes in the other direction.':
        'Abstand in Y: Abstand von einer Kopie zur nächsten, zwischen den gleichen Punkten der Kopien gemessen. Negativ geht in die andere Richtung.',
    'Count in {axis} ({count}) must be at least 1.':
        'Anzahl in {axis} ({count}) muss mindestens 1 sein.',
    'Spacing in {axis} must not be 0 with more than one copy.':
        'Abstand in {axis} darf bei mehr als einer Kopie nicht 0 sein.',
    'Mirror Pattern':
        'Spiegelmuster',
    'Line X':
        'Linie X',
    'Line Y':
        'Linie Y',
    'Line Angle':
        'Linienwinkel',
    'Repeats the cycles in it (indented below it in the list) mirrored across a line, set by a point on it and its direction. **They are the original.** Each cycle mills the original and its copy before the next one starts.':
        'Wiederholt die Zyklen darin (in der Liste eingerückt darunter) an einer Linie gespiegelt, die durch einen Punkt auf ihr und ihre Richtung festgelegt ist. **Sie sind das Original.** Jeder Zyklus fräst das Original und seine Kopie, bevor der nächste beginnt.',
    'Line X: X position of a point on the mirror line.':
        'Linie X: X-Position eines Punkts auf der Spiegellinie.',
    'Line Y: Y position of a point on the mirror line.':
        'Linie Y: Y-Position eines Punkts auf der Spiegellinie.',
    'Line Angle: direction of the mirror line in degrees. **90 is parallel to Y** (mirrors left and right), **0 is parallel to X** (mirrors front and back).':
        'Linienwinkel: Richtung der Spiegellinie in Grad. **90 ist parallel zu Y** (spiegelt links und rechts), **0 ist parallel zu X** (spiegelt vorne und hinten).',
    'Circle Pattern':
        'Kreismuster',
    'Count':
        'Anzahl',
    'Center X':
        'Mittelpunkt X',
    'Center Y':
        'Mittelpunkt Y',
    'Segment Angle':
        'Segmentwinkel',
    'Repeats the cycles in it (indented below it in the list) around a center point, **they turn with the pattern**. **They are the first copy.** Each cycle mills all its copies before the next one starts.':
        'Wiederholt die Zyklen darin (in der Liste eingerückt darunter) um einen Mittelpunkt, **sie drehen sich mit dem Muster**. **Sie sind die erste Kopie.** Jeder Zyklus fräst alle seine Kopien, bevor der nächste beginnt.',
    'Count: number of copies **including the first one**, at least 1.':
        'Anzahl: Anzahl der Kopien **einschließlich der ersten**, mindestens 1.',
    'Center X: center of the circle the copies are spread around.':
        'Mittelpunkt X: Mittelpunkt des Kreises, um den die Kopien verteilt werden.',
    'Center Y: center of the circle the copies are spread around.':
        'Mittelpunkt Y: Mittelpunkt des Kreises, um den die Kopien verteilt werden.',
    'Segment Angle: part of the circle the copies are spread over, counterclockwise, negative is clockwise. **360 spreads them evenly around the full circle.** Less puts the first and the last copy at the two ends of the segment, e.g. 3 copies over 90 are at 0, 45 and 90 degrees.':
        'Segmentwinkel: Teil des Kreises, über den die Kopien verteilt werden, gegen den Uhrzeigersinn, negativ im Uhrzeigersinn. **360 verteilt sie gleichmäßig über den ganzen Kreis.** Weniger setzt die erste und die letzte Kopie an die beiden Enden des Segments, z. B. liegen 3 Kopien über 90 bei 0, 45 und 90 Grad.',
    'Count ({count}) must be at least 1.':
        'Anzahl ({count}) muss mindestens 1 sein.',
    'Segment Angle must not be 0 with more than one copy.':
        'Segmentwinkel darf bei mehr als einer Kopie nicht 0 sein.',
    'Segment Angle ({angle}) must not be more than 360 degrees.':
        'Segmentwinkel ({angle}) darf nicht mehr als 360 Grad sein.',
    'Reset Rotation':
        'Drehung zurücksetzen',
    'Turns all rotary axes back to 0. The following cycles use the original coordinates of the part again.':
        'Dreht alle Drehachsen zurück auf 0. Die folgenden Zyklen verwenden wieder die ursprünglichen Koordinaten des Teils.',
    'Rotate Axes':
        'Achsen drehen',
    'A point of the part in the original work coordinates. **It becomes X0 Y0 Z0 of the following cycles**, so put it on the face to mill: Z0 is then that surface.':
        'Ein Punkt des Teils in den ursprünglichen Werkstückkoordinaten. **Er wird X0 Y0 Z0 der folgenden Zyklen**, lege ihn also auf die zu fräsende Fläche: Z0 ist dann diese Oberfläche.',
    'A Angle':
        'A-Winkel',
    'B Angle':
        'B-Winkel',
    'C Angle':
        'C-Winkel',
    'Rotation Point X':
        'Drehpunkt X',
    'Rotation Point Y':
        'Drehpunkt Y',
    'Rotation Point Z':
        'Drehpunkt Z',
    'Retracts, turns the rotary axes and stops, the following cycles are programmed for the part in that position. **Only B turns the program axes**, so Z always runs along the tool. A and C keep X, Y and Z parallel to the machine and move the rotation point with the table.':
        'Fährt hoch, dreht die Drehachsen und hält an, die folgenden Zyklen sind für das Teil in dieser Lage programmiert. **Nur B dreht die Programmachsen**, sodass Z immer entlang des Werkzeugs läuft. A und C lassen X, Y und Z parallel zur Maschine und bewegen den Drehpunkt mit dem Tisch.',
    'A Angle: table around X, **absolute** in degrees. Positive moves the +Y side of the table down.':
        'A-Winkel: Tisch um X, **absolut** in Grad. Positiv bewegt die +Y-Seite des Tischs nach unten.',
    'B Angle: head around Y, **absolute** in degrees. The program axes turn with the head.':
        'B-Winkel: Kopf um Y, **absolut** in Grad. Die Programmachsen drehen sich mit dem Kopf.',
    'C Angle: table around Z, **absolute** in degrees. Positive turns the table clockwise seen from above.':
        'C-Winkel: Tisch um Z, **absolut** in Grad. Positiv dreht den Tisch von oben gesehen im Uhrzeigersinn.',
    'Stock':
        'Rohteil',
    'Size from Cycles':
        'Größe aus Zyklen',
    'X Start':
        'X-Start',
    'Y Start':
        'Y-Start',
    'X Size':
        'X-Größe',
    'Y Size':
        'Y-Größe',
    'Z Top':
        'Z oben',
    'Z Bottom':
        'Z unten',
    'The raw material shown in the 3D view, the program begins with one. **It doesn\'t move the machine.** Add the machining with "Add Cycle". **Another Stock ("Add Other") begins a new operation**, e.g. for the part turned over: the cycles below it mill this stock, with their own zero, tool change and job. It starts as the full raw material, without what the operation before has milled.':
        'Das Rohmaterial in der 3D-Ansicht, das Programm beginnt mit einem. **Es bewegt die Maschine nicht.** Die Bearbeitung kommt mit "Zyklus hinzufügen". **Ein weiteres Rohteil ("Weiteres hinzufügen") beginnt eine neue Aufspannung**, z. B. für das umgedrehte Teil: Die Zyklen darunter fräsen dieses Rohteil, mit eigenem Nullpunkt, Werkzeugwechsel und Auftrag. Es beginnt als volles Rohmaterial, was die Aufspannung davor gefräst hat, wird nicht abgezogen.',
    "Material: what the program cuts, one of the materials of the tool database (Prepare). **Every tool change writes the cutting data of its tool in this material** into the job, so the job doesn't depend on the tool data stored on the machine.":
        'Werkstoff: was das Programm zerspant, einer der Werkstoffe der Werkzeugdatenbank (Vorbereiten). **Jeder Werkzeugwechsel schreibt die Schnittdaten seines Werkzeugs in diesem Werkstoff** in den Auftrag, so hängt der Auftrag nicht von den auf der Maschine gespeicherten Werkzeugdaten ab.',
    "Size from Cycles: the block around all cycles with a margin of 5 mm, cycles after a Rotate Axes don't count. **Typing a value below switches it off** and defines the stock, so does **Size from Part** around an imported STEP part.":
        'Größe aus Zyklen: der Quader um alle Zyklen mit 5 mm Rand, Zyklen nach Achsen drehen zählen nicht. **Ein Wert unten schaltet es aus** und legt das Rohteil fest, ebenso **Größe aus Teil** um ein importiertes STEP-Teil.',
    'X Start: X position of the corner of the stock, in workpiece coordinates.':
        'X-Start: X-Position der Ecke des Rohteils, in Werkstückkoordinaten.',
    'Y Start: Y position of the corner of the stock, in workpiece coordinates.':
        'Y-Start: Y-Position der Ecke des Rohteils, in Werkstückkoordinaten.',
    'X Size: length of the stock in X, from X Start in the positive direction.':
        'X-Größe: Länge des Rohteils in X, ab X-Start in positiver Richtung.',
    'Y Size: length of the stock in Y, from Y Start in the positive direction.':
        'Y-Größe: Länge des Rohteils in Y, ab Y-Start in positiver Richtung.',
    'Z Top: height of the top of the stock. With the zero on top of the stock it is 0.':
        'Z oben: Höhe der Oberseite des Rohteils. Mit dem Nullpunkt auf dem Rohteil ist sie 0.',
    'Z Bottom: height of the bottom of the stock, negative with the zero on top. A cut that reaches it leaves a hole through the stock in the 3D view.':
        'Z unten: Höhe der Unterseite des Rohteils, negativ mit dem Nullpunkt oben. Ein Schnitt, der sie erreicht, macht in der 3D-Ansicht ein Loch durch das Rohteil.',
    '{parameter} ({value}) must be larger than 0.':
        '{parameter} ({value}) muss größer als 0 sein.',
    'Z Top ({top}) must be above Z Bottom ({bottom}).':
        'Z oben ({top}) muss über Z unten ({bottom}) liegen.',
    'Tool Change':
        'Werkzeugwechsel',
    'Tool':
        'Werkzeug',
    "Selects a tool with M6 T<n>: the following cycles use its diameter and cutting data, and its length is applied as Z offset. **The job for the machine first defines the tool with its cutting data for the material of the Stock entry** (a Tool line), so the machine doesn't need it stored.":
        'Wählt ein Werkzeug mit M6 T<n>: die folgenden Zyklen verwenden seinen Durchmesser und seine Schnittdaten, seine Länge wird als Z-Versatz angewendet. **Der Auftrag für die Maschine legt das Werkzeug zuerst mit seinen Schnittdaten für den Werkstoff des Rohteils fest** (eine Tool-Zeile), so muss die Maschine es nicht gespeichert haben.',
    'Tool: one of the tools on the tools page ("Prepare"). If another tool is in the spindle, **the machine goes up and waits until you have changed it and press Resume.**':
        'Werkzeug: eines der Werkzeuge der Werkzeugseite ("Vorbereiten"). Ist ein anderes Werkzeug in der Spindel, **fährt die Maschine hoch und wartet, bis du es gewechselt hast und Fortsetzen drückst.**',
    'no tool data written, the machine uses the T{number} it has stored.':
        'keine Werkzeugdaten geschrieben, die Maschine verwendet das gespeicherte T{number}.',
    "The tool doesn't fit anywhere beside the path, its center would be {distance} away from it.":
        'Das Werkzeug passt nirgends neben den Pfad, seine Mitte wäre {distance} davon entfernt.',
    'There are too many side steps. Reduce Stock in XY.':
        'Es sind zu viele seitliche Zustellungen. Verringere Material in XY.',
    "The finishing pass would cut up to {depth} mm deep into the wall where the roughing with the Finishing Allowance doesn't fit. Reduce the Finishing Allowance or use a smaller tool.":
        'Der Schlichtdurchgang würde bis zu {depth} mm tief in die Wand schneiden, wo das Schruppen mit dem Schlichtaufmaß nicht hinpasst. Verringere das Schlichtaufmaß oder nimm ein kleineres Werkzeug.',
    'Z Position: height of the finished floor, the bottom of the last pass. **With the zero on top of the stock it is negative**, e.g. -5 for a 5 mm deep cut.':
        'Z-Position: Höhe des fertigen Bodens, die Unterseite des letzten Durchgangs. **Mit dem Nullpunkt auf dem Rohteil ist sie negativ**, z. B. -5 für einen 5 mm tiefen Schnitt.',
    'Stock in Z: **material above Z that gets removed**. The cut starts at Z + Stock in Z (the top of the material) and goes down to Z in equal passes, each at most the Step Z of the tool. The tool approaches at Z + Stock in Z + {safe} mm, but not lower than Z = {safe}.':
        'Material in Z: **Material über Z, das entfernt wird**. Der Schnitt beginnt bei Z + Material in Z (der Oberseite des Materials) und geht in gleichen Durchgängen bis Z hinunter, jeder höchstens die Zustellung Z des Werkzeugs. Das Werkzeug fährt auf Z + Material in Z + {safe} mm an, aber nicht tiefer als Z = {safe}.',
    "Finishing Allowance: material the roughing **leaves on the walls**, the first finishing pass removes it at the full height of the wall with the finishing feed. **The CAM leaves less if the tool's cutting cross-section is smaller than Finishing Allowance × Stock in Z.** 0: the roughing goes to the wall.":
        'Schlichtaufmaß: Material, das das Schruppen **an den Wänden stehen lässt**, der erste Schlichtdurchgang nimmt es mit der vollen Wandhöhe und dem Schlichtvorschub ab. **Das CAM lässt weniger stehen, wenn der Spanungsquerschnitt des Werkzeugs kleiner ist als Schlichtaufmaß × Material in Z.** 0: das Schruppen geht bis an die Wand.',
    'Finishing Passes: how many times the tool goes along the finished wall with the finishing feed, **all at the final size**: the first removes the Finishing Allowance, the others are spring passes that take off what the tool bent away from. At least 1.':
        'Schlichtdurchgänge: wie oft das Werkzeug mit dem Schlichtvorschub an der fertigen Wand entlangfährt, **alle auf Endmaß**: der erste nimmt das Schlichtaufmaß ab, die anderen sind Leerschnitte, die abnehmen, was das Werkzeug weggedrückt hat. Mindestens 1.',
    'Current values:':
        'Aktuelle Werte:',
    'cuts from Z = {top} down to Z = {z}, approach height Z = {approach}.':
        'schneidet von Z = {top} bis Z = {z}, Anfahrhöhe Z = {approach}.',
    'Needs a Tool Change before it, with cutting data for the material of the program: the CAM calculates the moves for that tool.':
        'Braucht davor einen Werkzeugwechsel mit Schnittdaten für den Werkstoff des Programms: das CAM berechnet die Bewegungen für dieses Werkzeug.',
    "The moves can't be calculated.":
        'Die Bewegungen können nicht berechnet werden.',
    'the machine stops the program here: ':
        'die Maschine hält das Programm hier an: ',
    'milling begins below Z0.':
        'das Fräsen beginnt unter Z0.',
    'Stock in Z ({stock}) is deeper than the cutter length of T{number} ({length}).':
        'Material in Z ({stock}) ist tiefer als die Schneidenlänge von T{number} ({length}).',
    'Stock in Z ({stock}) must be at least 0.1.':
        'Material in Z ({stock}) muss mindestens 0.1 sein.',
    'Finishing Allowance ({value}) must not be negative.':
        'Schlichtaufmaß ({value}) darf nicht negativ sein.',
    'Finishing Allowance ({value}) must be smaller than Stock in XY ({stock}).':
        'Schlichtaufmaß ({value}) muss kleiner sein als Material in XY ({stock}).',
    'Helix Ratio ({ratio}) must be above 0 and at most 1.':
        'Helix-Verhältnis ({ratio}) muss größer als 0 und höchstens 1 sein.',
    'Helix Ratio ({ratio}) is too small for this tool, the radius of the helix would be 0.':
        'Helix-Verhältnis ({ratio}) ist zu klein für dieses Werkzeug, der Radius der Helix wäre 0.',
    'Finishing Passes ({value}) must be a whole number, at least 1.':
        'Schlichtdurchgänge ({value}) muss eine ganze Zahl sein, mindestens 1.',
    'T{number} needs a diameter, Step Z and cutting cross-section above 0.':
        'T{number} braucht Durchmesser, Zustellung Z und Spanungsquerschnitt über 0.',
    'T{number} needs feeds above 0 (feed per tooth, finishing and plunge).':
        'T{number} braucht Vorschübe über 0 (Vorschub pro Zahn, Schlichten und Eintauchen).',
    'Finishing Passes ({value}) must not be negative.':
        'Schlichtdurchgänge ({value}) darf nicht negativ sein.',
    'inch':
        'Zoll',
    'feet':
        'Fuß',
    'micron':
        'Mikrometer',
    'This is a binary DXF, save it as ASCII DXF.':
        'Das ist ein binäres DXF, speichere es als ASCII-DXF.',
    'This is not an ASCII DXF file.':
        'Das ist keine ASCII-DXF-Datei.',
    'This is not a DXF file.':
        'Das ist keine DXF-Datei.',
    'no unit, read as mm':
        'keine Einheit, als mm gelesen',
    'The file is damaged ({error}).':
        'Die Datei ist beschädigt ({error}).',
    'The file has no lines, arcs, polylines, ellipses or splines in the XY plane.':
        'Die Datei hat keine Linien, Bögen, Polylinien, Ellipsen oder Splines in der XY-Ebene.',
    '{kind} in a tilted plane':
        '{kind} in einer geneigten Ebene',
    'SPLINE without control points':
        'SPLINE ohne Kontrollpunkte',
    'INSERT without its block':
        'INSERT ohne seinen Block',
    'The selected elements branch, a path has to be a single line. Ctrl + click removes an element.':
        'Die ausgewählten Elemente verzweigen sich, ein Pfad muss eine einzige Linie sein. Strg + Klick entfernt ein Element.',
    "The selected elements aren't connected to each other. Ctrl + click adds the missing ones or removes an element.":
        'Die ausgewählten Elemente hängen nicht zusammen. Strg + Klick fügt die fehlenden hinzu oder entfernt ein Element.',
    "The arc of path line {line} has a radius smaller than the offset ({offset}), the tool doesn't fit into it.":
        'Der Bogen in Pfadzeile {line} hat einen kleineren Radius als der Versatz ({offset}), das Werkzeug passt nicht hinein.',
    'Path line {line}: "{word}" is not G1, G2 or G3.':
        'Pfadzeile {line}: "{word}" ist nicht G1, G2 oder G3.',
    'Path line {line}: "{word}" is not a letter with a number.':
        'Pfadzeile {line}: "{word}" ist kein Buchstabe mit einer Zahl.',
    'Path line {line}: only X, Y, I and J are allowed, not "{word}".':
        'Pfadzeile {line}: nur X, Y, I und J sind erlaubt, nicht "{word}".',
    'Path line {line}: the first line is the start point, e.g. G1 X0 Y0.':
        'Pfadzeile {line}: die erste Zeile ist der Startpunkt, z. B. G1 X0 Y0.',
    'Path line {line}: G0 would interrupt the path, only the first line can be a G0.':
        'Pfadzeile {line}: G0 würde den Pfad unterbrechen, nur die erste Zeile darf ein G0 sein.',
    'Path line {line}: an arc needs its center as I and J (relative to its start).':
        'Pfadzeile {line}: ein Bogen braucht seinen Mittelpunkt als I und J (relativ zu seinem Start).',
    'Path line {line}: the arc has radius 0.':
        'Pfadzeile {line}: der Bogen hat den Radius 0.',
    "Path line {line}: the end point isn't on the circle, its distance to the center is {distance} instead of {radius}.":
        'Pfadzeile {line}: der Endpunkt liegt nicht auf dem Kreis, sein Abstand zum Mittelpunkt ist {distance} statt {radius}.',
    'The path needs a start point and at least one G1, G2 or G3 move.':
        'Der Pfad braucht einen Startpunkt und mindestens eine G1-, G2- oder G3-Bewegung.',
    'The offset ({offset}) is too large for the path, there is no room for the tool beside it.':
        'Der Versatz ({offset}) ist zu groß für den Pfad, neben ihm ist kein Platz für das Werkzeug.',
    '{distance} beside the path it splits into {count} separate parts.':
        'Im Abstand {distance} neben dem Pfad zerfällt er in {count} getrennte Teile.',
    "The path turns back on itself at the end of path line {line}, it can't be offset there.":
        'Der Pfad kehrt am Ende von Pfadzeile {line} in sich selbst um, dort kann er nicht versetzt werden.',
    "The offset ({offset}) doesn't fit at the end of path line {line}.":
        'Der Versatz ({offset}) passt nicht an das Ende von Pfadzeile {line}.',
    'The offset ({offset}) is too large for path line {line}, that part of the path would vanish.':
        'Der Versatz ({offset}) ist zu groß für Pfadzeile {line}, dieser Teil des Pfads würde verschwinden.',
    "The offset ({offset}) doesn't fit beside path line {line}: the tool would cut into path line {other}.":
        'Der Versatz ({offset}) passt nicht neben Pfadzeile {line}: das Werkzeug würde in Pfadzeile {other} schneiden.',
    "The offset of the path couldn't be calculated: a part of it doesn't close.":
        'Der Versatz des Pfads konnte nicht berechnet werden: ein Teil davon schließt sich nicht.',
    "A parameter is missing or isn't a number.":
        'Ein Parameter fehlt oder ist keine Zahl.',
    'The material "{material}" is not in the tool database, choose another one or add it on the Materials page (Prepare).':
        'Der Werkstoff "{material}" ist nicht in der Werkzeugdatenbank, wähle einen anderen oder lege ihn auf der Werkstoffseite an (Vorbereiten).',
    '{file} is not a SimpleCAM program':
        '{file} ist kein SimpleCAM-Programm',
    '{file} was saved by a newer version of SimpleCAM':
        '{file} wurde mit einer neueren Version von SimpleCAM gespeichert',
    'Diameter':
        'Durchmesser',
    'Length':
        'Länge',
    'Cutter Length':
        'Schneidenlänge',
    'Tooth Count':
        'Zähnezahl',
    'Feed per Tooth':
        'Vorschub pro Zahn',
    'Cutting Speed':
        'Schnittgeschwindigkeit',
    'Cutting Cross-Section':
        'Spanungsquerschnitt',
    'Step Z':
        'Zustellung Z',
    'Finishing Feed per Tooth':
        'Schlicht-Vorschub pro Zahn',
    'Plunge Feed per Tooth':
        'Eintauch-Vorschub pro Zahn',
    'Diameter of the cutter in mm. The cycles offset the toolpath by the radius.':
        'Durchmesser des Fräsers in mm. Die Zyklen versetzen die Werkzeugbahn um den Radius.',
    'Length: tool length relative to the reference (length 0), e.g. the stick-out from the spindle nose. A longer tool has a larger value. M6 applies it as SET_GCODE_OFFSET Z.':
        'Länge: Werkzeuglänge relativ zur Referenz (Länge 0), z. B. der Überstand aus der Spindelnase. Ein längeres Werkzeug hat einen größeren Wert. M6 wendet sie als SET_GCODE_OFFSET Z an.',
    'Cutter Length: usable length of the cutting edges. A cycle that cuts deeper aborts with an error.':
        'Schneidenlänge: nutzbare Länge der Schneiden. Ein Zyklus, der tiefer schneidet, bricht mit einem Fehler ab.',
    'Tooth Count: number of flutes, used for the feed (RPM * feed per tooth * tooth count).':
        'Zähnezahl: Anzahl der Schneiden, für den Vorschub (Drehzahl * Vorschub pro Zahn * Zähnezahl).',
    'Feed per Tooth in mm, from the cutting data of the tool and material.':
        'Vorschub pro Zahn in mm, aus den Schnittdaten von Werkzeug und Werkstoff.',
    'Cutting Cross-Section in mm²: maximum engaged area (depth * width), the cycles use it to limit the stepover (area / depth) and the depth of full-width cuts like slots.':
        'Spanungsquerschnitt in mm²: größte Eingriffsfläche (Tiefe * Breite), die Zyklen begrenzen damit die seitliche Zustellung (Fläche / Tiefe) und die Tiefe von Schnitten mit voller Breite wie Nuten.',
    'Step Z: maximum depth per pass in mm.':
        'Zustellung Z: größte Tiefe pro Durchgang in mm.',
    "Corner Radius in mm: rounding of the cutting edge at the tip. **0 for a flat end mill, half the diameter for a ball end mill.** It leaves a fillet of that radius between wall and floor. Only in the CAM, the machine doesn't use it.":
        'Eckenradius in mm: Rundung der Schneide an der Spitze. **0 für einen Schaftfräser, der halbe Durchmesser für einen Kugelfräser.** Er lässt eine Hohlkehle mit diesem Radius zwischen Wand und Boden. Nur im CAM, die Maschine verwendet ihn nicht.',
    "Shank Diameter in mm: the part of the cutter above the cutter length, clamped in the collet. The same as the diameter unless you change it (smaller for a necked cutter, larger for a small cutter on a 3 or 6 mm shank). For the drawing and the collision check of the simulation, the machine doesn't use it.":
        'Schaftdurchmesser in mm: der Teil des Fräsers über der Schneidenlänge, in der Spannzange gespannt. Gleich wie der Durchmesser, außer du änderst ihn (kleiner für einen Fräser mit Freischliff, größer für einen kleinen Fräser auf einem 3- oder 6-mm-Schaft). Für die Zeichnung und die Kollisionsprüfung der Simulation, die Maschine verwendet ihn nicht.',
    'Finishing Feed per Tooth in mm, for the finishing passes (the last pass along a finished wall or floor). Usually smaller than the feed per tooth.':
        'Schlicht-Vorschub pro Zahn in mm, für die Schlichtdurchgänge (der letzte Durchgang an einer fertigen Wand oder einem fertigen Boden). Meist kleiner als der Vorschub pro Zahn.',
    'Plunge Feed per Tooth in mm, for moves down into the material: helix entries of the pockets, the ramp of a closed profile, drilling and the plunge of a slot.':
        'Eintauch-Vorschub pro Zahn in mm, für Bewegungen nach unten ins Material: Helix-Eintauchen der Taschen, die Rampe einer geschlossenen Kontur, Bohren und das Eintauchen einer Nut.',
    'D{diameter} {count}-flute':
        'D{diameter} {count}-Schneider',
    'Corner Radius':
        'Eckenradius',
    'Shank Diameter':
        'Schaftdurchmesser',
    'Cutting data of the tools before the material database, rename it to the material they were for.':
        'Schnittdaten der Werkzeuge aus der Zeit vor der Werkstoffdatenbank, benenne ihn nach dem Werkstoff um, für den sie galten.',
    'Material':
        'Werkstoff',
    ' (copy)':
        ' (Kopie)',
    "T{number} is not in the tool library, M6 stops if the machine doesn't have it.":
        'T{number} ist nicht in der Werkzeugbibliothek, M6 hält an, wenn die Maschine es nicht hat.',
    'T{number} has no cutter, choose one on the tools page (Prepare).':
        'T{number} hat keinen Fräser, wähle einen auf der Werkzeugseite (Vorbereiten).',
    'The program has no material, choose it on the Stock entry. The cutting data of the tools depend on it, without it the moves can\'t be calculated.':
        'Das Programm hat keinen Werkstoff, wähle ihn beim Rohteil. Die Schnittdaten der Werkzeuge hängen davon ab, ohne ihn können die Bewegungen nicht berechnet werden.',
    'The material "{material}" of the program is not in the tool database.':
        'Der Werkstoff "{material}" des Programms ist nicht in der Werkzeugdatenbank.',
    '{cutter} (T{number}) has no cutting data for {material}. Add them on the Cutters or Materials page (Prepare).':
        '{cutter} (T{number}) hat keine Schnittdaten für {material}. Lege sie auf der Fräser- oder Werkstoffseite an (Vorbereiten).',
    'the file has no tool_table, define a tool on the machine first':
        'die Datei hat keine tool_table, lege zuerst ein Werkzeug auf der Maschine an',
    'the file has no tool definitions (Tool TOOL_NUMBER=... lines)':
        'die Datei hat keine Werkzeugdefinitionen (Zeilen Tool TOOL_NUMBER=...)',
    'Prepare':
        'Vorbereiten',
    'RPM':
        'Drehzahl',
    'Feed':
        'Vorschub',
    'Finish Feed':
        'Schlicht-Vorschub',
    'Plunge Feed':
        'Eintauch-Vorschub',
    'cutter {id}':
        'Fräser {id}',
    'Paste':
        'Einfügen',
    'Copy':
        'Kopieren',
    'Cut':
        'Ausschneiden',
    'Paste below':
        'Darunter einfügen',
    'Turn off':
        'Ausschalten',
    'Turn on':
        'Einschalten',
    'Move up':
        'Nach oben',
    'Move down':
        'Nach unten',
    'Shift Position':
        'Position verschieben',
    'Rotate':
        'Drehen',
    'Turned off: the machine skips it. Tick it to turn it on.':
        'Ausgeschaltet: die Maschine überspringt ihn. Häkchen setzen, um ihn einzuschalten.',
    'Step {unit}':
        'Schritt {unit}',
    'Jog':
        'Verfahren',
    'Move {axis} by the step, {sign}':
        '{axis} um den Schritt verfahren, {sign}',
    'Turn {axis} by the step with Rotate_Axes, around the rotation point it has now':
        '{axis} mit Rotate_Axes um den Schritt drehen, um den aktuellen Drehpunkt',
    'Spindle':
        'Spindel',
    'rpm':
        'U/min',
    'Spindle: running':
        'Spindel: läuft',
    'Spindle: off':
        'Spindel: aus',
    'Spindle speed, within the range of the machine data (Settings)':
        'Spindeldrehzahl, im Bereich der Maschinendaten (Einstellungen)',
    'Set':
        'Setzen',
    'Stop':
        'Stopp',
    'Stop the spindle':
        'Die Spindel stoppen',
    'Start the spindle with this speed, or change its speed while it runs. It runs until it is stopped':
        'Die Spindel mit dieser Drehzahl starten oder die Drehzahl ändern, während sie läuft. Sie läuft, bis sie gestoppt wird',
    'Work Zero':
        'Werkstücknullpunkt',
    'The tool tip becomes {position} of the program (G92). While the axes are turned it is only valid until the next Rotate_Axes':
        'Die Werkzeugspitze wird {position} des Programms (G92). Solange die Achsen gedreht sind, gilt das nur bis zum nächsten Rotate_Axes',
    'Datum':
        'Nullpunkt',
    'Number of the saved work zero':
        'Nummer des gespeicherten Werkstücknullpunkts',
    'Save the current work zero under this number (tool independent)':
        'Den aktuellen Werkstücknullpunkt unter dieser Nummer speichern (unabhängig vom Werkzeug)',
    'Make the work zero saved under this number the current one':
        'Den unter dieser Nummer gespeicherten Werkstücknullpunkt zum aktuellen machen',
    'Move To':
        'Fahren zu',
    'Home':
        'Referenz',
    "Home the axes that aren't homed":
        'Referenzfahrt der Achsen, die noch nicht referenziert sind',
    'Rest':
        'Ruhe',
    'The resting position':
        'Die Ruheposition',
    'The position to change the tool':
        'Die Position zum Werkzeugwechsel',
    'Jog {axis} {distance}':
        'Verfahren {axis} {distance}',
    'Messages':
        'Meldungen',
    'G-code command, e.g. M114 (Enter sends it)':
        'G-Code-Befehl, z. B. M114 (Enter sendet ihn)',
    'Send':
        'Senden',
    'History':
        'Verlauf',
    'Clear History':
        'Verlauf leeren',
    'The single cycles sent to the machine, the newest first. A click loads one with its tool, to change it and run it again':
        'Die an die Maschine gesendeten Einzelzyklen, der neueste zuerst. Ein Klick lädt einen mit seinem Werkzeug, um ihn zu ändern und erneut auszuführen',
    'The kind of cycle':
        'Die Art des Zyklus',
    'Send this cycle to the machine and run it, with the tool chosen above':
        'Diesen Zyklus an die Maschine senden und ausführen, mit dem oben gewählten Werkzeug',
    'Add to Program':
        'Ins Programm',
    'Put a copy of this cycle into the program, below the selected cycle':
        'Eine Kopie dieses Zyklus ins Programm einfügen, unter dem ausgewählten Zyklus',
    'The tool the cycle runs with. If the machine has another one, the job changes to this one first (M6 with its data)':
        'Das Werkzeug, mit dem der Zyklus läuft. Hat die Maschine ein anderes, wechselt der Auftrag zuerst zu diesem (M6 mit seinen Daten)',
    'Choose a cycle.':
        'Wähle einen Zyklus.',
    'There are no tools yet, define one with Prepare.':
        'Es gibt noch keine Werkzeuge, lege eines unter Vorbereiten an.',
    "A parameter isn't a number.":
        'Ein Parameter ist keine Zahl.',
    'shank Ø{diameter}':
        'Schaft Ø{diameter}',
    '{count} teeth':
        '{count} Schneiden',
    '{feed} mm per tooth':
        '{feed} mm pro Zahn',
    'A number or a calculation, e.g. 40/2, -5-2 or 3*(2+1.5)':
        'Eine Zahl oder eine Rechnung, z. B. 40/2, -5-2 oder 3*(2+1.5)',
    'T{number}: not in the tool library':
        'T{number}: nicht in der Werkzeugbibliothek',
    '(none)':
        '(keiner)',
    '{name}: not in the tool database':
        '{name}: nicht in der Werkzeugdatenbank',
    'Left mouse: rotate    Ctrl + left or middle mouse: move    Wheel: zoom    Click: choose an edge or a surface of the selected import':
        'Linke Maustaste: drehen    Strg + linke oder mittlere Maustaste: verschieben    Mausrad: zoomen    Klick: eine Kante oder Fläche des ausgewählten Imports wählen',
    'Ticked: the 3D view shows the grid and the axes':
        'Angehakt: die 3D-Ansicht zeigt das Raster und die Achsen',
    'Part':
        'Teil',
    'Ticked: the 3D view shows the finished part of a STEP import for all cycles and in the simulation. Not ticked: only while the import is selected':
        'Angehakt: die 3D-Ansicht zeigt das fertige Teil eines STEP-Imports bei allen Zyklen und in der Simulation. Nicht angehakt: nur solange der Import ausgewählt ist',
    "The solid of this part isn't closed, so the cycles can't be checked against it.":
        'Der Körper dieses Teils ist nicht geschlossen, darum können die Zyklen nicht mit ihm verglichen werden.',
    'The tool cuts into the imported part {part}.':
        'Das Werkzeug schneidet in das importierte Teil {part}.',
    'The first place is near X{x} Y{y} Z{z}.':
        'Die erste Stelle ist bei X{x} Y{y} Z{z}.',
    'Show all cycles':
        'Alle Zyklen zeigen',
    'Ticked: the views show the whole program. Not ticked: only the cycles up to the selected one, to step through the program':
        'Angehakt: die Ansichten zeigen das ganze Programm. Nicht angehakt: nur die Zyklen bis zum ausgewählten, um durch das Programm zu gehen',
    'Visualization':
        'Ansicht',
    'Tool of the machine':
        'Werkzeug der Maschine',
    ' (only {axes} here)':
        ' (hier nur {axes})',
    ' and ':
        ' und ',
    '    Shift: move the whole cycle':
        '    Umschalt: den ganzen Zyklus verschieben',
    'Drag: move this point':
        'Ziehen: diesen Punkt verschieben',
    'Drag: change {parameter}':
        'Ziehen: {parameter} ändern',
    'Drag: move the floor (Z) or the top of the material    Shift: move the whole cut up or down':
        'Ziehen: den Boden (Z) oder die Oberseite des Materials verschieben    Umschalt: den ganzen Schnitt nach oben oder unten verschieben',
    '    Alt: no snapping    Esc: cancel':
        '    Alt: nicht einrasten    Esc: abbrechen',
    'Click a value or its column for an explanation. **Double-click or type to change it**, it is saved right away. A right-click deletes the cutting data of a row.':
        'Klicke auf einen Wert oder seine Spalte für eine Erklärung. **Doppelklicken oder tippen, um ihn zu ändern**, er wird sofort gespeichert. Ein Rechtsklick löscht die Schnittdaten einer Zeile.',
    'Feed in mm/min: RPM × feed per tooth × tooth count.':
        'Vorschub in mm/min: Drehzahl × Vorschub pro Zahn × Zähnezahl.',
    'Finish Feed in mm/min: RPM × finishing feed per tooth × tooth count.':
        'Schlicht-Vorschub in mm/min: Drehzahl × Schlicht-Vorschub pro Zahn × Zähnezahl.',
    'Plunge Feed in mm/min: RPM × plunge feed per tooth × tooth count.':
        'Eintauch-Vorschub in mm/min: Drehzahl × Eintauch-Vorschub pro Zahn × Zähnezahl.',
    'Comment: anything worth remembering about this cutter in this material, e.g. coolant, chip clearing or how the surface came out.':
        'Kommentar: alles, was man sich zu diesem Fräser in diesem Werkstoff merken sollte, z. B. Kühlung, Spanabfuhr oder wie die Oberfläche wurde.',
    'Cutting Data':
        'Schnittdaten',
    'Modify':
        'Ändern',
    'Add Cutting Data':
        'Schnittdaten hinzufügen',
    'Delete {name}?':
        '{name} löschen?',
    'For {cutter} in {material}: ':
        'Für {cutter} in {material}: ',
    'RPM {rpm}, feed {feed} mm/min, finishing feed {finish} mm/min, plunge feed {plunge} mm/min.':
        'Drehzahl {rpm}, Vorschub {feed} mm/min, Schlicht-Vorschub {finish} mm/min, Eintauch-Vorschub {plunge} mm/min.',
    'Duplicate (with its cutting data)':
        'Duplizieren (mit seinen Schnittdaten)',
    'Delete':
        'Löschen',
    'Create one with "{button}" first.':
        'Lege zuerst einen mit "{button}" an.',
    'There is nothing to add: every combination already has cutting data.':
        'Es gibt nichts hinzuzufügen: jede Kombination hat schon Schnittdaten.',
    '{cutter} in {material}':
        '{cutter} in {material}',
    'the cutter':
        'den Fräser',
    'Delete the cutting data of {name}':
        'Schnittdaten von {name} löschen',
    'Delete the cutting data of {name}?':
        'Schnittdaten von {name} löschen?',
    'Cutter':
        'Fräser',
    'Cutters':
        'Fräser',
    'New Cutter':
        'Neuer Fräser',
    'Name: e.g. "4 mm 3-flute carbide, aluminium". The tools on the tools page choose a cutter by it.':
        'Name: z. B. "4 mm 3-Schneider VHM, Aluminium". Die Werkzeuge auf der Werkzeugseite wählen einen Fräser danach aus.',
    'Comment: anything about this cutter, e.g. coating, supplier, where it is stored.':
        'Kommentar: alles zu diesem Fräser, z. B. Beschichtung, Lieferant, wo er gelagert ist.',
    'No cutters yet. Create one with "New Cutter": its geometry, then its cutting data for each material with "Add Cutting Data". The tools on the tools page use a cutter.':
        'Noch keine Fräser. Lege einen mit "Neuer Fräser" an: seine Geometrie, dann seine Schnittdaten für jeden Werkstoff mit "Schnittdaten hinzufügen". Die Werkzeuge auf der Werkzeugseite verwenden einen Fräser.',
    'no tool yet':
        'noch kein Werkzeug',
    '**{cutter}**: used by {tools}, cutting data for {count} of {total} materials. Click a value or its name for an explanation.':
        '**{cutter}**: verwendet von {tools}, Schnittdaten für {count} von {total} Werkstoffen. Klicke auf einen Wert oder seinen Namen für eine Erklärung.',
    'New Material...':
        'Neuer Werkstoff...',
    'Name of the material:':
        'Name des Werkstoffs:',
    'Delete {cutter} and its cutting data?':
        '{cutter} und seine Schnittdaten löschen?',
    "{tools} use it and won't have a cutter then.":
        '{tools} verwenden ihn und haben dann keinen Fräser.',
    'Materials':
        'Werkstoffe',
    'New Material':
        'Neuer Werkstoff',
    'Name: e.g. "Aluminium 6082". **Programs refer to the material by its name** (Stock entry), a program of the old name has to choose it again after renaming.':
        'Name: z. B. "Aluminium 6082". **Programme verweisen über den Namen auf den Werkstoff** (beim Rohteil), ein Programm mit dem alten Namen muss ihn nach dem Umbenennen neu wählen.',
    'Comment: anything about this material, e.g. coolant, clamping, how it behaves.':
        'Kommentar: alles zu diesem Werkstoff, z. B. Kühlung, Spannen, wie er sich verhält.',
    'Name':
        'Name',
    'Comment':
        'Kommentar',
    'No materials yet. Create one with "New Material", then the cutting data of each cutter in it with "Add Cutting Data". A program chooses its material on the Stock entry.':
        'Noch keine Werkstoffe. Lege einen mit "Neuer Werkstoff" an, dann mit "Schnittdaten hinzufügen" die Schnittdaten jedes Fräsers darin. Ein Programm wählt seinen Werkstoff beim Rohteil.',
    '**{material}**: cutting data for {count} of {total} cutters. Click a value or its name for an explanation.':
        '**{material}**: Schnittdaten für {count} von {total} Fräsern. Klicke auf einen Wert oder seinen Namen für eine Erklärung.',
    'Delete {material} and its cutting data? Programs of this material have to choose another one.':
        '{material} und seine Schnittdaten löschen? Programme mit diesem Werkstoff müssen einen anderen wählen.',
    'Scale':
        'Maßstab',
    'Scale: multiplies the size of the drawing, 1 keeps it. The unit of the file is already converted to mm.':
        'Maßstab: vervielfacht die Größe der Zeichnung, 1 behält sie. Die Einheit der Datei ist schon in mm umgerechnet.',
    'Drawing':
        'Zeichnung',
    'Open Drawing or Part':
        'Zeichnung oder Teil öffnen',
    'Drawings and Parts (*.dxf *.step *.stp);;All Files (*)':
        'Zeichnungen und Teile (*.dxf *.step *.stp);;Alle Dateien (*)',
    'Failed to read {file}:\n{error}':
        '{file} konnte nicht gelesen werden:\n{error}',
    'Loaded {file} ({unit}).':
        '{file} geladen ({unit}).',
    'Not read: ':
        'Nicht gelesen: ',
    'Add a cycle':
        'Zyklus hinzufügen',
    'Add a tool change, rotation or G-code line':
        'Werkzeugwechsel, Drehung oder G-Code-Zeile hinzufügen',
    'Save, load, create a program':
        'Programm speichern, laden, neu anlegen',
    'Undo, redo':
        'Rückgängig, Wiederholen',
    '{undo}, {redo} or Ctrl+Shift+Z':
        '{undo}, {redo} oder Strg+Umschalt+Z',
    'Copy, cut, paste cycles':
        'Zyklen kopieren, ausschneiden, einfügen',
    'Move the selected cycles up, down':
        'Ausgewählte Zyklen nach oben, nach unten',
    'Duplicate the selected cycles':
        'Ausgewählte Zyklen duplizieren',
    'Shift, rotate the selected cycles':
        'Ausgewählte Zyklen verschieben, drehen',
    'Rename':
        'Umbenennen',
    'Rename the selected cycle':
        'Ausgewählten Zyklus umbenennen',
    '**Name:** your own name for the cycle in the list, e.g. what it mills. It is saved in the program and changes nothing on the machine. Empty: the list shows the kind of the cycle.':
        '**Name:** dein eigener Name für den Zyklus in der Liste, z. B. was er fräst. Er wird im Programm gespeichert und ändert an der Maschine nichts. Leer: Die Liste zeigt die Art des Zyklus.',
    'Turn the selected cycles off or on':
        'Ausgewählte Zyklen aus- oder einschalten',
    'Delete the selected cycles':
        'Ausgewählte Zyklen löschen',
    'Shift, rotate all cycles':
        'Alle Zyklen verschieben, drehen',
    'Getting Started':
        'Erste Schritte',
    "\nSimpleCAM puts a milling program together from cycles: a pocket, a slot, a hole, ... The program is saved as a file with the cycles and their parameters. For the machine **the app calculates every move** of the cycles (the passes, the tool radius, the patterns) with the tool chosen in the program, and writes them into a G-code job. A cycle needs a **Tool Change before it**, with cutting data for the material of the program, else it can't be sent.\n\n## The usual way\n- **Prepare > Cutters** and **Materials**: enter your cutters and their cutting data per material once, **Prepare > Tools** puts the cutters into numbered tools.\n- **New** or **Load** in the bottom bar of the Program page, choose the **Material** on the Stock entry.\n- **Add Other > Tool Change** selects the tool for the cycles after it.\n- **Add Cycle** adds the machining, its parameters are in the middle column.\n- Check the views and the red marks of errors, then **Save**.\n- Run it from the **Machine** page with **Send Program**.\n\n## Coordinates\nZ is the floor of a cut and **Stock in Z** the material above it that gets removed. With the workpiece zero on top of the stock, **Z is usually negative**: Z = -5 and Stock in Z = 5 cut 5 mm deep.\n\nThe program doesn't set the workpiece zero, the machine keeps its current one. Set it on the machine before starting.\n":
        '\nSimpleCAM setzt ein Fräsprogramm aus Zyklen zusammen: eine Tasche, eine Nut, eine Bohrung, ... Das Programm wird als Datei mit den Zyklen und ihren Parametern gespeichert. Für die Maschine **berechnet die App jede Bewegung** der Zyklen (die Durchgänge, den Werkzeugradius, die Muster) mit dem im Programm gewählten Werkzeug und schreibt sie in einen G-Code-Auftrag. Ein Zyklus braucht **davor einen Werkzeugwechsel** mit Schnittdaten für den Werkstoff des Programms, sonst kann er nicht gesendet werden.\n\n## Der übliche Weg\n- **Vorbereiten > Fräser** und **Werkstoffe**: gib deine Fräser und ihre Schnittdaten pro Werkstoff einmal ein, **Vorbereiten > Werkzeuge** macht aus den Fräsern nummerierte Werkzeuge.\n- **Neu** oder **Laden** in der unteren Leiste der Programmseite, wähle den **Werkstoff** beim Rohteil.\n- **Weiteres hinzufügen > Werkzeugwechsel** wählt das Werkzeug für die Zyklen danach.\n- **Zyklus hinzufügen** fügt die Bearbeitung hinzu, ihre Parameter stehen in der mittleren Spalte.\n- Prüfe die Ansichten und die roten Fehlermarkierungen, dann **Speichern**.\n- Starte es auf der Seite **Maschine** mit **Programm senden**.\n\n## Koordinaten\nZ ist der Boden eines Schnitts und **Material in Z** das Material darüber, das entfernt wird. Mit dem Werkstücknullpunkt auf dem Rohteil ist **Z meistens negativ**: Z = -5 und Material in Z = 5 schneiden 5 mm tief.\n\nDas Programm setzt den Werkstücknullpunkt nicht, die Maschine behält ihren aktuellen. Setze ihn vor dem Start an der Maschine.\n',
    'Program and Cycle List':
        'Programm und Zyklusliste',
    '\nThe buttons on the right of the bottom bar switch between the pages **Program**, **Machine**, **Prepare**, **Settings** and **Help**, the one shown is marked; left of them are the actions of the page. The boxes of a page can be made wider or narrower by dragging the gap between them.\n\nThe left column lists the cycles in the order the machine runs them. The **Stock** at the top is the raw material, it doesn\'t move the machine. Its **Shape** is a block or a round bar along X, Y or Z. With an imported STEP part, **Size from Part** sets its size to the part plus the margins you choose. Press it again after a change of the part.\n\n**Add Other > Stock (new Operation)** begins another operation, e.g. for the back of the part. The cycles below it, up to the next Stock, mill this stock:\n\n- Each operation has its own stock, material, zero and datum, and **begins with a Tool Change of its own**. The rotary axes are at 0 there.\n- The views, the simulation and the collision check show **the operation of the selected cycle**. Its stock is the full raw material, **what the operation before has milled isn\'t taken off**: give it the size the part has then.\n- **Each operation is a job of its own.** On the Machine page **Send Operation** sends the one of the selected cycle, Export asks which one. Clamp the part and set its zero in between. **Send All Operations** runs all of them in one job, see the guide of the Machine page.\n- **Work Zero** of each Stock chooses its zero: **Datum 1, 2, ...** is one saved on the machine, which the job loads at its start. To define it, move the tool to the zero of the part on the Machine page, set X, Y and Z to 0 there and press **Save** beside that Datum number. With two datums two parts can be clamped beside each other. **Current one** keeps the zero the machine has.\n- Shifting or rotating all cycles works on the selected operation.\n\n- **Add Cycle** and **Add Other** insert a new cycle below the selected one.\n- Drag a cycle in the list to move it, or right-click it to move, duplicate, shift, rotate, copy, cut, turn off or delete it.\n- **Name**, the first parameter (or **F2**), gives a cycle a name of your own. The small line below it in the list shows **its first point and the floor Z, and on the right how long it runs**, a pattern with all its copies. The time is that of the simulation at 100 % feed, without tool changes.\n- **Ctrl + click** selects several cycles, **Shift + click** a range of them. Moving, dragging, duplicating, shifting, rotating, copying, turning off and deleting then work on all of them, the parameters show the one clicked last.\n- The **checkbox** of a cycle turns it off without deleting it: **the machine skips it** (it is left out of the job), the views leave it out unless it is selected, and a turned off tool change or Rotate Axes doesn\'t change the following cycles. Tick it to turn it on again.\n- **Copy and paste** works between programs: the cycles go to the clipboard and are pasted below the selected cycle. In a text editor the copied cycles paste as their G-code lines.\n- **Modify Program** shifts or rotates all cycles at once and has Undo and Redo.\n- A cycle with a **red background** would stop the program on the machine, its tooltip and the top bar say why.\n- A cycle with an **orange background** cuts into the finished part of a STEP import, see Geometry Import.\n- **Load** offers the programs opened last, "Browse..." opens any file. Programs to try are in the folder **Examples/Programs** of the app.\n- The program name shows a * while there are unsaved changes. Loading another program or closing the window asks to save them.\n\n## Patterns\nA **Grid**, **Circle** or **Mirror Pattern** repeats all cycles in it. They are indented below it in the list and keep their own parameters, which describe the first copy.\n\n- To repeat cycles you already have, select them (they have to follow each other), right-click them and choose **Repeat with Pattern**. **Add Cycle** also makes a pattern with a new cycle in it.\n- **Patterns can be in patterns**: repeat a pattern like any other cycle, e.g. a circle of holes in a grid.\n- **Select a cycle in the pattern** to add or paste another one below it. With the pattern selected it goes below the whole pattern.\n- **Into Pattern above** and **Out of Pattern** in the right-click menu move a cycle in or out. When you drag a cycle below the last one of a pattern, move the mouse to the right to put it in, to the left to take it out.\n- In these patterns **each cycle mills all its copies before the next one starts.** So a tool change in a pattern runs only once: drill all holes, change the tool, mill all pockets. Custom G-code in a pattern runs once too. Rotate Axes can\'t be in a pattern.\n- The **Rotary Pattern** is different: it turns the axis A or C for each copy and **runs all its cycles there before it turns on**, tool changes too, e.g. to mill the same holes on 4 sides of a part. Put a Rotate Axes before it if the first side isn\'t the top. Its cycles describe the first copy, its center is a point on the line it turns around, in the original coordinates of the part. At the end the axis turns back. It can hold other patterns, but can\'t be in one itself.\n- Moving, copying, turning off and deleting a pattern also does it with the cycles in it.\n':
        '\nDie Schaltflächen rechts in der unteren Leiste wechseln zwischen den Seiten **Programm**, **Maschine**, **Vorbereiten**, **Einstellungen** und **Hilfe**, die gezeigte ist markiert; links davon sind die Aktionen der Seite. Die Kästen einer Seite lassen sich breiter oder schmaler machen, indem man die Lücke zwischen ihnen zieht.\n\nDie linke Spalte listet die Zyklen in der Reihenfolge, in der die Maschine sie ausführt. Das **Rohteil** oben ist das Rohmaterial, es bewegt die Maschine nicht. Seine **Form** ist ein Quader oder eine Rundstange entlang X, Y oder Z. Mit einem importierten STEP-Teil setzt **Größe aus Teil** seine Größe auf das Teil plus die Ränder, die du wählst. Drücke es nach einer Änderung des Teils noch einmal.\n\n**Weiteres hinzufügen > Rohteil (neue Aufspannung)** beginnt eine weitere Aufspannung, z. B. für die Rückseite des Teils. Die Zyklen darunter, bis zum nächsten Rohteil, fräsen dieses Rohteil:\n\n- Jede Aufspannung hat ihr eigenes Rohteil, Material, ihren eigenen Nullpunkt und Bezug und **beginnt mit einem eigenen Werkzeugwechsel**. Die Drehachsen stehen dort auf 0.\n- Die Ansichten, die Simulation und die Kollisionsprüfung zeigen **die Aufspannung des ausgewählten Zyklus**. Ihr Rohteil ist das volle Rohmaterial, **was die Aufspannung davor gefräst hat, fehlt darin nicht**: Gib ihm die Größe, die das Teil dann hat.\n- **Jede Aufspannung ist ein eigener Auftrag.** Auf der Seite Maschine sendet **Aufspannung senden** die des ausgewählten Zyklus, der Export fragt, welche. Spanne dazwischen das Teil um und setze seinen Nullpunkt. **Alle senden** führt alle in einem Auftrag aus, siehe die Anleitung der Seite Maschine.\n- **Werkstücknullpunkt** jedes Rohteils wählt seinen Nullpunkt: **Nullpunkt 1, 2, ...** ist einer, der auf der Maschine gespeichert ist, der Auftrag lädt ihn am Anfang. Um ihn festzulegen, fahre auf der Seite Maschine mit dem Werkzeug zum Nullpunkt des Teils, setze dort X, Y und Z auf 0 und drücke **Speichern** neben dieser Nullpunktnummer. Mit zwei Nullpunkten können zwei Teile nebeneinander gespannt sein. **Aktueller** behält den, den die Maschine hat.\n- Alle Zyklen verschieben oder drehen wirkt auf die ausgewählte Aufspannung.\n\n- **Zyklus hinzufügen** und **Weiteres hinzufügen** fügen einen neuen Zyklus unter dem ausgewählten ein.\n- Ziehe einen Zyklus in der Liste, um ihn zu verschieben, oder klicke ihn mit rechts an, um ihn zu verschieben, zu duplizieren, zu versetzen, zu drehen, zu kopieren, auszuschneiden, auszuschalten oder zu löschen.\n- **Name**, der erste Parameter (oder **F2**), gibt einem Zyklus einen eigenen Namen. Die kleine Zeile darunter in der Liste zeigt **seinen ersten Punkt und den Boden Z, und rechts, wie lange er läuft**, bei einem Muster mit allen Kopien. Die Zeit ist die der Simulation bei 100 % Vorschub, ohne Werkzeugwechsel.\n- **Strg + Klick** wählt mehrere Zyklen aus, **Umschalt + Klick** einen Bereich. Verschieben, Ziehen, Duplizieren, Versetzen, Drehen, Kopieren, Ausschalten und Löschen wirken dann auf alle, die Parameter zeigen den zuletzt angeklickten.\n- Das **Häkchen** eines Zyklus schaltet ihn aus, ohne ihn zu löschen: **die Maschine überspringt ihn** (er fehlt im Auftrag), die Ansichten lassen ihn weg, außer er ist ausgewählt, und ein ausgeschalteter Werkzeugwechsel oder Achsen drehen ändert die folgenden Zyklen nicht. Setze das Häkchen, um ihn wieder einzuschalten.\n- **Kopieren und Einfügen** funktioniert zwischen Programmen: die Zyklen kommen in die Zwischenablage und werden unter dem ausgewählten Zyklus eingefügt. In einem Texteditor werden die kopierten Zyklen als ihre G-Code-Zeilen eingefügt.\n- **Programm ändern** verschiebt oder dreht alle Zyklen auf einmal und hat Rückgängig und Wiederholen.\n- Ein Zyklus mit **rotem Hintergrund** würde das Programm auf der Maschine anhalten, sein Tooltip und die obere Leiste sagen warum.\n- Ein Zyklus mit **orangem Hintergrund** schneidet in das fertige Teil eines STEP-Imports, siehe Geometrie-Import.\n- **Laden** bietet die zuletzt geöffneten Programme an, "Durchsuchen..." öffnet jede Datei. Programme zum Ausprobieren liegen im Ordner **Examples/Programs** der App.\n- Der Programmname zeigt ein *, solange es ungespeicherte Änderungen gibt. Beim Laden eines anderen Programms oder Schließen des Fensters wird gefragt, ob sie gespeichert werden sollen.\n\n## Muster\nEin **Raster-**, **Kreis-** oder **Spiegelmuster** wiederholt alle Zyklen darin. Sie stehen in der Liste eingerückt darunter und behalten ihre eigenen Parameter, die die erste Kopie beschreiben.\n\n- Um vorhandene Zyklen zu wiederholen, wähle sie aus (sie müssen direkt aufeinander folgen), klicke sie mit der rechten Maustaste an und wähle **Mit Muster wiederholen**. **Zyklus hinzufügen** erstellt auch ein Muster mit einem neuen Zyklus darin.\n- **Muster können in Mustern sein**: wiederhole ein Muster wie jeden anderen Zyklus, z. B. einen Lochkreis in einem Raster.\n- **Wähle einen Zyklus im Muster**, um darunter einen weiteren hinzuzufügen oder einzufügen. Ist das Muster ausgewählt, kommt er unter das ganze Muster.\n- **Ins Muster darüber** und **Aus dem Muster** im Rechtsklick-Menü verschieben einen Zyklus hinein oder heraus. Ziehst du einen Zyklus unter den letzten eines Musters, bewege die Maus nach rechts, um ihn hineinzulegen, nach links, um ihn herauszunehmen.\n- In diesen Mustern **fräst jeder Zyklus alle seine Kopien, bevor der nächste beginnt.** Ein Werkzeugwechsel im Muster läuft daher nur einmal: alle Löcher bohren, Werkzeug wechseln, alle Taschen fräsen. Auch eigener G-Code im Muster läuft einmal. Achsen drehen kann nicht in einem Muster sein.\n- Das **Drehmuster** ist anders: es dreht die Achse A oder C für jede Kopie und **führt dort alle seine Zyklen aus, bevor es weiterdreht**, auch Werkzeugwechsel, z. B. um die gleichen Bohrungen auf 4 Seiten eines Teils zu fräsen. Setze ein Achsen drehen davor, wenn die erste Seite nicht die Oberseite ist. Seine Zyklen beschreiben die erste Kopie, seine Mitte ist ein Punkt auf der Linie, um die es dreht, in den ursprünglichen Koordinaten des Teils. Am Ende dreht die Achse zurück. Es kann andere Muster enthalten, aber selbst in keinem sein.\n- Verschieben, Kopieren, Ausschalten und Löschen eines Musters gilt auch für die Zyklen darin.\n',
    'Parameters':
        'Parameter',
    '\nThe middle column holds the parameters of the selected cycle.\n\n- **Click the name of a parameter** to see its explanation and picture in the top bar without changing it. Clicking into the input shows them too.\n- The pictures show what a parameter means, the orange part is the selected parameter.\n- **Number inputs calculate**: 40/2, 3*2.5+1, (10+4)/2, pi*10. A comma works as a decimal point. The result is shown when you press Enter or leave the input.\n- An input with a **red frame** is the reason of an error, the top bar shows the error in red.\n- Tool numbers are chosen from the tool library, so only existing tools can be selected.\n':
        '\nDie mittlere Spalte enthält die Parameter des ausgewählten Zyklus.\n\n- **Klicke auf den Namen eines Parameters**, um seine Erklärung und sein Bild in der oberen Leiste zu sehen, ohne ihn zu ändern. Ein Klick in das Eingabefeld zeigt sie auch.\n- Die Bilder zeigen, was ein Parameter bedeutet, der orange Teil ist der ausgewählte Parameter.\n- **Zahlenfelder rechnen**: 40/2, 3*2.5+1, (10+4)/2, pi*10. Ein Komma geht als Dezimalpunkt. Das Ergebnis erscheint, wenn du Enter drückst oder das Feld verlässt.\n- Ein Feld mit **rotem Rahmen** ist der Grund eines Fehlers, die obere Leiste zeigt den Fehler in Rot.\n- Werkzeugnummern werden aus der Werkzeugbibliothek gewählt, so lassen sich nur vorhandene Werkzeuge auswählen.\n',
    'Views':
        'Ansichten',
    'Keyboard Shortcuts':
        'Tastenkürzel',
    'Tools':
        'Werkzeuge',
    "\nThe tool database is stored apart from the programs, so every program uses the same tools. Changes are saved right away. It has three pages under **Prepare**:\n\n- **Cutters**: the catalog of cutter types with their geometry (diameter, cutter length, flutes, the corner radius at the tip, the shank diameter above the cutter length, by default the diameter) and a comment. The table on the right holds **the cutting data of the cutter in each material**: cutting speed, feed per tooth, finishing and plunge feed per tooth, cutting cross-section, Step Z and a comment. RPM and feeds are calculated like the machine does.\n- **Materials**: the materials with a comment, and the same cutting data seen from the material: one row per cutter.\n- **Tools**: the numbered tools of the machine. Each one is **a cutter of the catalog and its length** in the holder. The same cutter can be in several tools. A tool is named after its cutter and shows the cutter's geometry, which can also be changed there (that changes the cutter, so every tool with it). **A double-click on a tool opens its cutter**, for its cutting data.\n\n**Add Cutting Data** adds a row for a material (or cutter) that has none yet, **double-click or type** into a cell to change it, a **right-click** on a row deletes it. **Modify** (or a right-click in the list) duplicates or deletes an entry, a duplicate keeps its cutting data.\n\n## In a program\n- Choose the **Material** on the Stock entry.\n- **Tool Change** (M6 T<n>) selects a tool for the cycles after it. **The job for the machine writes the tool with its cutting data in that material before M6**, so the machine doesn't need the tool stored. A tool change is red if the database can't give the data: no material, no cutter or no cutting data for the combination.\n- If the machine has another tool, it goes up, turns the spindle off and **waits until you have changed the tool and press Resume**, in the prompt of the app or in Mainsail. The views use the radius of the tool's cutter, before the first tool change a radius of 2.5 mm.\n\n## Machine\n- **Export to Machine** (Tools page) writes a .gcode file with one Tool line per tool in a material you choose. Run it on the machine to use the tools by hand.\n- **Import from Machine** reads the machine's CNC_Mill/variables.cfg or an exported tools file. Each tool gets a cutter with the same geometry (a new one if there is none) and its cutting data for the material you name.\n":
        '\nDie Werkzeugdatenbank wird getrennt von den Programmen gespeichert, so verwendet jedes Programm dieselben Werkzeuge. Änderungen werden sofort gespeichert. Sie hat drei Seiten unter **Vorbereiten**:\n\n- **Fräser**: der Katalog der Fräsertypen mit ihrer Geometrie (Durchmesser, Schneidenlänge, Schneiden, der Eckenradius an der Spitze, der Schaftdurchmesser über der Schneidenlänge, standardmäßig der Durchmesser) und einem Kommentar. Die Tabelle rechts enthält **die Schnittdaten des Fräsers in jedem Werkstoff**: Schnittgeschwindigkeit, Vorschub pro Zahn, Schlicht- und Eintauch-Vorschub pro Zahn, Spanungsquerschnitt, Zustellung Z und einen Kommentar. Drehzahl und Vorschübe werden berechnet wie auf der Maschine.\n- **Werkstoffe**: die Werkstoffe mit einem Kommentar und dieselben Schnittdaten vom Werkstoff aus gesehen: eine Zeile pro Fräser.\n- **Werkzeuge**: die nummerierten Werkzeuge der Maschine. Jedes ist **ein Fräser aus dem Katalog und seine Länge** im Halter. Derselbe Fräser kann in mehreren Werkzeugen sein. Ein Werkzeug ist nach seinem Fräser benannt und zeigt dessen Geometrie, die sich auch dort ändern lässt (das ändert den Fräser, also jedes Werkzeug damit). **Ein Doppelklick auf ein Werkzeug öffnet seinen Fräser**, für seine Schnittdaten.\n\n**Schnittdaten hinzufügen** fügt eine Zeile für einen Werkstoff (oder Fräser) hinzu, der noch keine hat, **Doppelklicken oder Tippen** in eine Zelle ändert sie, ein **Rechtsklick** auf eine Zeile löscht sie. **Ändern** (oder ein Rechtsklick in der Liste) dupliziert oder löscht einen Eintrag, ein Duplikat behält seine Schnittdaten.\n\n## In einem Programm\n- Wähle den **Werkstoff** beim Rohteil.\n- **Werkzeugwechsel** (M6 T<n>) wählt ein Werkzeug für die Zyklen danach. **Der Auftrag für die Maschine schreibt das Werkzeug mit seinen Schnittdaten in diesem Werkstoff vor M6**, so muss die Maschine das Werkzeug nicht gespeichert haben. Ein Werkzeugwechsel ist rot, wenn die Datenbank die Daten nicht liefern kann: kein Werkstoff, kein Fräser oder keine Schnittdaten für die Kombination.\n- Hat die Maschine ein anderes Werkzeug, fährt sie hoch, schaltet die Spindel aus und **wartet, bis du das Werkzeug gewechselt hast und Fortsetzen drückst**, in der Meldung der App oder in Mainsail. Die Ansichten verwenden den Radius des Fräsers des Werkzeugs, vor dem ersten Werkzeugwechsel einen Radius von 2.5 mm.\n\n## Maschine\n- **An Maschine exportieren** (Werkzeugseite) schreibt eine .gcode-Datei mit einer Tool-Zeile pro Werkzeug in einem Werkstoff deiner Wahl. Führe sie auf der Maschine aus, um die Werkzeuge von Hand zu verwenden.\n- **Von Maschine importieren** liest die CNC_Mill/variables.cfg der Maschine oder eine exportierte Werkzeugdatei. Jedes Werkzeug bekommt einen Fräser mit derselben Geometrie (einen neuen, wenn es keinen gibt) und seine Schnittdaten für den Werkstoff, den du angibst.\n',
    'Geometry Import':
        'Geometrie-Import',
    'Rotary Axes':
        'Drehachsen',
    '\n**Add Other > Rotate Axes** turns the rotary axes and mills the cycles after it on the turned part. A turns the table around X, C is mounted on A and turns around Z, B tilts the head around Y.\n\n- The point X Y Z becomes **the zero of the cycles after it**, so a point on the face to mill makes Z0 that surface.\n- **Reset Rotation** turns all axes back to 0 and the original zero.\n- The views show cycles on the turned part in purple, where they land on the part.\n- The views assume all axes are at 0 when the program starts.\n':
        '\n**Weiteres hinzufügen > Achsen drehen** dreht die Drehachsen und fräst die Zyklen danach am gedrehten Teil. A dreht den Tisch um X, C sitzt auf A und dreht um Z, B neigt den Kopf um Y.\n\n- Der Punkt X Y Z wird **der Nullpunkt der Zyklen danach**, ein Punkt auf der zu fräsenden Fläche macht also Z0 zu dieser Oberfläche.\n- **Drehung zurücksetzen** dreht alle Achsen zurück auf 0 und den ursprünglichen Nullpunkt.\n- Die Ansichten zeigen Zyklen am gedrehten Teil in Lila, dort wo sie auf dem Teil landen.\n- Die Ansichten nehmen an, dass alle Achsen beim Programmstart auf 0 stehen.\n',
    'Machine':
        'Maschine',
    "\nThe **Machine** page runs the program of the Program page on the machine, through Moonraker (the server Mainsail uses too). Mainsail keeps working next to it.\n\n- Enter the **IP address** of the machine on the right and press Connect. Port 7125 is used unless the address ends in :port. The app reconnects by itself and remembers the address.\n- **Open Mainsail** opens the web interface of the machine in the browser, for what the app doesn't do (console history, config files, webcam, updates).\n- The bar at the top shows the connection, the job with its progress and the feed override of the potentiometer.\n- **Send Program** writes the job of the program as it is (saved or not), uploads it into the folder SimpleCAM on the machine and starts it. With several operations the button names the one it sends, that of the selected cycle.\n- **Send All Operations** runs all operations in one job, **with as few tool changes as possible**: with a tool in the spindle every part is milled that needs it next. The cycles of one operation keep their order. All parts are clamped at the same time, each Stock has its own saved **Datum** as Work Zero. The question before the start shows the order. Between the parts the tool goes up to the highest Z. **The simulation shows one operation at a time**, so leave room for the tool and the spindle between the parts.\n- **Send Selected** runs only the selected cycles, **Start from Selected** the program from the first selected cycle to the end. Both first set **the tool and the rotary position the program has there**, so they run like inside the program.\n- Every start asks first. Cycles with errors are refused, correct them on the Program page.\n- The views show **the tool of the machine in green** where it is now, on the turned part too, and the right column its position in program and machine coordinates.\n- With a **machine model** (Settings > Edit Machine Model) the 3D view shows the machine as it stands now, **Machine** shows or hides it. The part lies at **the work zero that is active on the machine**, not at the datum of the Stock. The zero and the travel of the model have to match the real machine for that.\n- While a job of this program runs, its **current cycle is marked green** in the list and named in the top bar. The machine reads the job a little ahead, so the mark can switch a moment before the tool gets there.\n- **For a tool change** the machine goes up to the highest Z, turns the spindle off, parks like with Pause and waits. A prompt names the tool, on every page of the app and in Mainsail. Put the tool in and press **Resume** in either one, the other prompt closes. Cancel Job ends the job: **no tool is active then**, so the next job asks for its tool again. If the tool is in the spindle already, the job doesn't stop.\n- **Pause**, **Resume** and **Cancel** control the running job. Pause turns the laser off, goes up to the highest Z, turns the spindle off and parks at the highest Y in the middle of X. Resume goes back over the paused point, turns the spindle on again, moves down and turns the laser on again if it was on (only with the laser safety closed). Cancel turns the laser off, goes up to the highest Z, turns the spindle off and the rotary axes back to 0, **the work zero stays**. The feed override stays on the potentiometer.\n- The machine uses **the work zero it has now**, set it before starting, or the saved **Datum** chosen as the Work Zero of the Stock. The question before the start says which one.\n- **Jog** moves X, Y and Z by the chosen step (A, B and C by an angle, only the axes the machine has, with Rotate_Axes around the current rotation point). An axis with an **Increment** in the machine model turns by whole increments, at least one. Off while a job runs.\n- **Spindle**: Set starts the spindle with the speed beside it (or changes it while it runs), Stop stops it, e.g. to touch the part at a low speed. The range comes from the machine data, the speed it starts with from the settings. **It keeps running until it is stopped**, also when the app is closed. Off while a job runs.\n- **Work Zero**: X = 0, Y = 0, Z = 0 make the tool tip that coordinate (G92), **Datum** saves and loads work zeros by number. A zero set while the axes are turned is only valid until the next Rotate_Axes.\n- **Move To**: Home homes the axes that aren't homed, Rest and Tool Change move to those positions.\n- The tab **Single Cycle** programs one cycle without changing the program: choose its kind, the tool (it starts on the tool of the machine) and its parameters, the views show it in orange over the program. Above the buttons is its **estimated time**, without the tool change. **Run Cycle** runs it with the work zero and the rotary position the machine has now, changing the tool first if the machine has another one. **Add to Program** puts a copy below the selected cycle. **History** below lists the cycles sent this way, with the values that differ from the one of the same kind before. **A click loads one with its tool**, replacing the inputs, to change it and run it again. A right-click deletes it. The cutting data come from the tool database as it is now.\n- **Messages** shows what the machine answers (errors in red) and what the app sent. The line below sends a single command, Up and Down bring back earlier ones.\n":
        '\nDie Seite **Maschine** führt das Programm der Programmseite auf der Maschine aus, über Moonraker (den Server, den auch Mainsail verwendet). Mainsail funktioniert daneben weiter.\n\n- Gib rechts die **IP-Adresse** der Maschine ein und drücke Verbinden. Port 7125 wird verwendet, außer die Adresse endet auf :Port. Die App verbindet sich von selbst neu und merkt sich die Adresse.\n- **Mainsail öffnen** öffnet die Weboberfläche der Maschine im Browser, für das, was die App nicht macht (Konsolenverlauf, Konfigurationsdateien, Webcam, Updates).\n- Die Leiste oben zeigt die Verbindung, den Auftrag mit seinem Fortschritt und den Vorschub-Override des Potentiometers.\n- **Programm senden** schreibt den Auftrag des Programms so, wie es ist (gespeichert oder nicht), lädt ihn in den Ordner SimpleCAM auf der Maschine hoch und startet ihn. Bei mehreren Aufspannungen nennt die Schaltfläche die, die sie sendet, die des ausgewählten Zyklus.\n- **Alle senden** führt alle Aufspannungen in einem Auftrag aus, **mit so wenigen Werkzeugwechseln wie möglich**: Mit einem Werkzeug in der Spindel wird jedes Teil gefräst, das es als Nächstes braucht. Die Zyklen einer Aufspannung behalten ihre Reihenfolge. Alle Teile sind gleichzeitig gespannt, jedes Rohteil hat seinen eigenen gespeicherten **Nullpunkt** als Werkstücknullpunkt. Die Frage vor dem Start zeigt die Reihenfolge. Zwischen den Teilen fährt das Werkzeug auf die höchste Z-Position. **Die Simulation zeigt immer nur eine Aufspannung**, lass also zwischen den Teilen Platz für Werkzeug und Spindel.\n- **Auswahl senden** führt nur die ausgewählten Zyklen aus, **Ab Auswahl starten** das Programm vom ersten ausgewählten Zyklus bis zum Ende. Beide setzen zuerst **das Werkzeug und die Drehlage, die das Programm dort hat**, so laufen sie wie innerhalb des Programms.\n- Vor jedem Start wird gefragt. Zyklen mit Fehlern werden abgelehnt, korrigiere sie auf der Programmseite.\n- Die Ansichten zeigen **das Werkzeug der Maschine in Grün** dort, wo es gerade ist, auch am gedrehten Teil, und die rechte Spalte seine Position in Programm- und Maschinenkoordinaten.\n- Mit einem **Maschinenmodell** (Einstellungen > Maschinenmodell bearbeiten) zeigt die 3D-Ansicht die Maschine, wie sie gerade steht, **Maschine** zeigt oder versteckt sie. Das Teil liegt am **Nullpunkt, der auf der Maschine aktiv ist**, nicht am Nullpunkt des Rohteils im Programm. Dafür müssen Nullpunkt und Verfahrweg des Modells zur echten Maschine passen.\n- Während ein Auftrag dieses Programms läuft, ist sein **aktueller Zyklus in der Liste grün markiert** und in der oberen Leiste genannt. Die Maschine liest den Auftrag etwas voraus, daher kann die Markierung kurz wechseln, bevor das Werkzeug dort ist.\n- **Für einen Werkzeugwechsel** fährt die Maschine auf die höchste Z-Position, schaltet die Spindel aus, parkt wie bei Pause und wartet. Eine Meldung nennt das Werkzeug, auf jeder Seite der App und in Mainsail. Setze das Werkzeug ein und drücke in einer der beiden **Fortsetzen**, die andere Meldung schließt sich. Auftrag abbrechen beendet den Auftrag: **dann ist kein Werkzeug aktiv**, der nächste Auftrag fragt also wieder nach seinem Werkzeug. Ist das Werkzeug schon in der Spindel, hält der Auftrag nicht an.\n- **Pause**, **Fortsetzen** und **Abbrechen** steuern den laufenden Auftrag. Pause schaltet den Laser aus, fährt auf das höchste Z, schaltet die Spindel aus und parkt beim höchsten Y in der Mitte von X. Fortsetzen fährt zurück über den Pausenpunkt, schaltet die Spindel wieder ein, fährt hinunter und schaltet den Laser wieder ein, wenn er an war (nur mit geschlossener Lasersicherung). Abbrechen schaltet den Laser aus, fährt auf das höchste Z, schaltet die Spindel aus und dreht die Drehachsen auf 0 zurück, **der Werkstücknullpunkt bleibt**. Der Vorschub-Override bleibt auf dem Potentiometer.\n- Die Maschine verwendet **den Werkstücknullpunkt, den sie gerade hat**, setze ihn vor dem Start. Oder den gespeicherten **Nullpunkt**, der am Rohteil als Werkstücknullpunkt gewählt ist. Die Frage vor dem Start sagt, welcher es ist.\n- **Verfahren** bewegt X, Y und Z um den gewählten Schritt (A, B und C um einen Winkel, nur die Achsen, die die Maschine hat, mit Rotate_Axes um den aktuellen Drehpunkt). Eine Achse mit einer **Schrittweite** im Maschinenmodell dreht um ganze Schritte, mindestens einen. Aus, während ein Auftrag läuft.\n- **Spindel**: Setzen startet die Spindel mit der Drehzahl daneben (oder ändert sie, während sie läuft), Stopp hält sie an, z. B. um das Teil mit kleiner Drehzahl anzutasten. Der Bereich kommt aus den Maschinendaten, die Drehzahl am Anfang aus den Einstellungen. **Sie läuft, bis sie gestoppt wird**, auch wenn die App geschlossen wird. Aus, während ein Auftrag läuft.\n- **Werkstücknullpunkt**: X = 0, Y = 0, Z = 0 machen die Werkzeugspitze zu dieser Koordinate (G92), **Nullpunkt** speichert und lädt Werkstücknullpunkte nach Nummer. Ein Nullpunkt, der bei gedrehten Achsen gesetzt wird, gilt nur bis zum nächsten Rotate_Axes.\n- **Fahren zu**: Referenz fährt die Achsen an, die noch nicht referenziert sind, Ruhe und Werkzeugwechsel fahren zu diesen Positionen.\n- Der Reiter **Einzelzyklus** programmiert einen Zyklus, ohne das Programm zu ändern: wähle seine Art, das Werkzeug (es beginnt mit dem Werkzeug der Maschine) und seine Parameter, die Ansichten zeigen ihn orange über dem Programm. Über den Knöpfen steht seine **geschätzte Zeit**, ohne den Werkzeugwechsel. **Zyklus ausführen** führt ihn mit dem Werkstücknullpunkt und der Drehlage aus, die die Maschine gerade hat, und wechselt zuerst das Werkzeug, wenn die Maschine ein anderes hat. **Ins Programm** fügt eine Kopie unter dem ausgewählten Zyklus ein. **Verlauf** darunter listet die so gesendeten Zyklen, mit den Werten, die sich vom vorherigen der gleichen Art unterscheiden. **Ein Klick lädt einen mit seinem Werkzeug** und ersetzt die Eingaben, um ihn zu ändern und erneut auszuführen. Ein Rechtsklick löscht ihn. Die Schnittdaten kommen aus der Werkzeugdatenbank, wie sie jetzt ist.\n- **Meldungen** zeigt, was die Maschine antwortet (Fehler in Rot) und was die App gesendet hat. Die Zeile darunter sendet einen einzelnen Befehl, Pfeil hoch und runter holen frühere zurück.\n',
    'Settings':
        'Einstellungen',
    'Machine Setup (Klipper)':
        'Maschine einrichten (Klipper)',
    "\nThe jobs are plain G1/G2/G3 moves, split into pieces of at most 0.2 s so the feed override acts quickly, plus a few small macros (tool, spindle, rotary axes). They are in the folder **Macros** of the app, a copy of the Klipper config directory (~/printer_data/config).\n\n- Copy changed files to the printer and **restart Klipper**.\n- **Don't overwrite CNC_Mill/variables.cfg** on the printer: there it holds the tool table and the saved workpiece zeros.\n- Programs define their tools themselves. To use tools by hand, load them with the file of **Export to Machine** or define one with the macro Tool.\n- **Set the workpiece zero** before starting a program, e.g. with Set_Workpiece_Coordinates X=0 Y=0 Z=0. Save_Current_Coord_Sys DAT=n and Load_Saved_Coord_Sys DAT=n keep zeros.\n- Before each cycle the job checks that the active tool has **the radius the moves were calculated for** (Check_Tool) and stops the program if not.\n- Between cycles with the same tool **the spindle keeps running**, it stops at a tool change, a rotation, your own G-code and the end of the program.\n- After a restart of Klipper the workpiece zero is gone: load or set it again.\n- **The setup guide is Macros/README.md** in the folder of the app: installing, what to adapt to your machine, calibrating the spindle and the rotary axes, and what to do when something stops.\n":
        '\nDie Aufträge sind einfache G1/G2/G3-Bewegungen, in Stücke von höchstens 0.2 s geteilt, damit der Vorschub-Override schnell wirkt, dazu einige kleine Makros (Werkzeug, Spindel, Drehachsen). Sie liegen im Ordner **Macros** der App, einer Kopie des Klipper-Konfigurationsordners (~/printer_data/config).\n\n- Kopiere geänderte Dateien auf den Drucker und **starte Klipper neu**.\n- Auf dem Drucker **CNC_Mill/variables.cfg nicht überschreiben**: dort stehen die Werkzeugtabelle und die gespeicherten Werkstücknullpunkte.\n- Programme legen ihre Werkzeuge selbst fest. Um Werkzeuge von Hand zu verwenden, lade sie mit der Datei von **An Maschine exportieren** oder lege eines mit dem Makro Tool an.\n- **Setze den Werkstücknullpunkt** vor dem Start eines Programms, z. B. mit Set_Workpiece_Coordinates X=0 Y=0 Z=0. Save_Current_Coord_Sys DAT=n und Load_Saved_Coord_Sys DAT=n behalten Nullpunkte.\n- Vor jedem Zyklus prüft der Auftrag, ob das aktive Werkzeug **den Radius hat, für den die Bewegungen berechnet wurden** (Check_Tool), und hält das Programm sonst an.\n- Zwischen Zyklen mit demselben Werkzeug **läuft die Spindel weiter**, sie hält bei einem Werkzeugwechsel, einer Drehung, eigenem G-Code und am Programmende an.\n- Nach einem Neustart von Klipper ist der Werkstücknullpunkt weg: neu laden oder setzen.\n- **Die Anleitung zur Einrichtung ist Macros/README.md** im Ordner der App (auf Englisch): Installation, was an die eigene Maschine angepasst werden muss, Spindel und Drehachsen kalibrieren und was zu tun ist, wenn etwas stoppt.\n',
    'Help':
        'Hilfe',
    'Guides':
        'Anleitungen',
    'Cycles':
        'Zyklen',
    'Patterns':
        'Muster',
    'Other':
        'Weiteres',
    'Klipper macro:':
        'Klipper-Makro:',
    'Click a parameter to see it in the pictures.':
        'Klicke auf einen Parameter, um ihn in den Bildern zu sehen.',
    'How to fill a pattern and put one into another: see the guide Program and Cycle List.':
        'Wie man ein Muster füllt und eines in ein anderes setzt: siehe die Anleitung Programm und Zyklusliste.',
    'No job':
        'Kein Auftrag',
    'Running':
        'Läuft',
    'Paused':
        'Pausiert',
    'Finished':
        'Fertig',
    'Cancelled':
        'Abgebrochen',
    'Stopped by an error':
        'Durch einen Fehler angehalten',
    'Turned off, the machine skips it':
        'Ausgeschaltet, die Maschine überspringt ihn',
    'Program':
        'Programm',
    'Estimated time: {time}':
        'Geschätzte Zeit: {time}',
    'Calculated from the feeds at 100 % and the accelerations of the machine data, like in the simulation. Without the tool change and the way to the cycle and back':
        'Berechnet aus den Vorschüben bei 100 % und den Beschleunigungen der Maschinendaten, wie in der Simulation. Ohne den Werkzeugwechsel und den Weg zum Zyklus und zurück',
    "The tool database can't be read, so there are no tools, cutters and materials now. The damaged file was kept as:\n{file}\n\nTo get them back, close the app and put an older version of the file there as {name}.":
        'Die Werkzeugdatenbank kann nicht gelesen werden, deshalb gibt es jetzt keine Werkzeuge, Fräser und Materialien. Die beschädigte Datei wurde aufbewahrt als:\n{file}\n\nUm sie zurückzubekommen, schließe die App und lege eine ältere Version der Datei als {name} dorthin.',
    'Single Cycle':
        'Einzelzyklus',
    'The cycles of the program, select the ones to send':
        'Die Zyklen des Programms, wähle die zu sendenden aus',
    'Program one cycle here and run it, without changing the program':
        'Hier einen Zyklus programmieren und ausführen, ohne das Programm zu ändern',
    'IP address, e.g. 192.168.1.50':
        'IP-Adresse, z. B. 192.168.1.50',
    'Address of the machine (Moonraker). Port 7125 unless given as address:port':
        'Adresse der Maschine (Moonraker). Port 7125, außer als Adresse:Port angegeben',
    'Connect':
        'Verbinden',
    'Open Mainsail':
        'Mainsail öffnen',
    'The web interface of the machine in the browser, e.g. for its console, config and webcam':
        'Die Weboberfläche der Maschine im Browser, z. B. für ihre Konsole, Konfiguration und Webcam',
    'Send Program':
        'Programm senden',
    'Send Selected':
        'Auswahl senden',
    'Start from Selected':
        'Ab Auswahl starten',
    'Pause':
        'Pause',
    'Resume':
        'Fortsetzen',
    'Cancel':
        'Abbrechen',
    'Upload the program to the machine and start it':
        'Das Programm auf die Maschine hochladen und starten',
    'Run only the selected cycles, with the tool and rotary position they have in the program':
        'Nur die ausgewählten Zyklen ausführen, mit dem Werkzeug und der Drehlage, die sie im Programm haben',
    'Run the program from the first selected cycle to the end, with the tool and rotary position it has there':
        'Das Programm vom ersten ausgewählten Zyklus bis zum Ende ausführen, mit dem Werkzeug und der Drehlage, die es dort hat',
    'Pause the job, the machine stops after the current move':
        'Den Auftrag pausieren, die Maschine hält nach der aktuellen Bewegung an',
    'Continue the paused job':
        'Den pausierten Auftrag fortsetzen',
    'Stop the job':
        'Den Auftrag beenden',
    'The machine changes to T{number} first.':
        'Die Maschine wechselt zuerst zu T{number}.',
    'It runs with T{number}, the tool the machine has.':
        'Er läuft mit T{number}, dem Werkzeug, das die Maschine hat.',
    'Run Cycle':
        'Zyklus ausführen',
    'Run {cycle} on the machine?':
        '{cycle} auf der Maschine ausführen?',
    'The machine uses the work zero and the rotary position it has now.':
        'Die Maschine verwendet den Werkstücknullpunkt und die Drehlage, die sie gerade hat.',
    'Added {cycle} to the program.':
        '{cycle} zum Programm hinzugefügt.',
    'the program':
        'das Programm',
    'the selected cycles':
        'die ausgewählten Zyklen',
    'the program from cycle {number} on':
        'das Programm ab Zyklus {number}',
    'The machine would stop the job at these cycles, correct them on the program page first:':
        'Die Maschine würde den Auftrag bei diesen Zyklen anhalten, korrigiere sie zuerst auf der Programmseite:',
    'Starts with tool T{number}.':
        'Beginnt mit Werkzeug T{number}.',
    'The program changes the tool itself.':
        'Das Programm wechselt das Werkzeug selbst.',
    'No tool change before these cycles, the machine keeps its current tool.':
        'Kein Werkzeugwechsel vor diesen Zyklen, die Maschine behält ihr aktuelles Werkzeug.',
    'The machine uses the work zero it has now.':
        'Die Maschine verwendet den Werkstücknullpunkt, den sie gerade hat.',
    'Warnings:':
        'Warnungen:',
    'Send to Machine':
        'An Maschine senden',
    'Run {what} ({file}) on the machine?':
        '{what} ({file}) auf der Maschine ausführen?',
    'Cancel Job':
        'Auftrag abbrechen',
    'Stop the job on the machine?':
        'Den Auftrag auf der Maschine beenden?',
    'Not connected: enter the address of the machine':
        'Nicht verbunden: gib die Adresse der Maschine ein',
    'Connecting to {host} …':
        'Verbinde mit {host} …',
    '{host}: Klipper is {state}':
        '{host}: Klipper ist {state}',
    '{host}: ready':
        '{host}: bereit',
    'Cycle {cycle}':
        'Zyklus {cycle}',
    'Feed {percent} %':
        'Vorschub {percent} %',
    'Reconnect':
        'Neu verbinden',
    'Turned:':
        'Gedreht:',
    'Active tool:':
        'Aktives Werkzeug:',
    'none':
        'keines',
    'Homed axes:':
        'Referenzierte Achsen:',
    'Job:':
        'Auftrag:',
    'Klipper is {state}.':
        'Klipper ist {state}.',
    'SimpleCAM Programs (*{extension});;All Files (*)':
        'SimpleCAM-Programme (*{extension});;Alle Dateien (*)',
    'Add Cycle':
        'Zyklus hinzufügen',
    'Add Other':
        'Weiteres hinzufügen',
    'Modify Program':
        'Programm ändern',
    'Save':
        'Speichern',
    'Load':
        'Laden',
    'New':
        'Neu',
    '{count} cycles':
        '{count} Zyklen',
    '✓  Copied {what}. Paste with {key} below the selected cycle, also in another program.':
        '✓  {what} kopiert. Mit {key} unter dem ausgewählten Zyklus einfügen, auch in einem anderen Programm.',
    'Paste: the clipboard holds no cycles. Copy a cycle in the list first ({key}).':
        'Einfügen: die Zwischenablage enthält keine Zyklen. Kopiere zuerst einen Zyklus in der Liste ({key}).',
    'Add a cycle with "Add Cycle" or load a program. Select a cycle to see what it does, click into a parameter for an explanation.':
        'Füge mit "Zyklus hinzufügen" einen Zyklus hinzu oder lade ein Programm. Wähle einen Zyklus, um zu sehen, was er macht, klicke in einen Parameter für eine Erklärung.',
    'There are no tools yet. Define a tool first with "Prepare".':
        'Es gibt noch keine Werkzeuge. Lege zuerst unter "Vorbereiten" ein Werkzeug an.',
    'Undo':
        'Rückgängig',
    'Redo':
        'Wiederholen',
    'Shift all Cycles':
        'Alle Zyklen verschieben',
    'Rotate all Cycles':
        'Alle Zyklen drehen',
    "The program contains a grid pattern or a Rotate Axes. A grid always runs along X and Y and the angles of the axes don't turn with the program, so it can't be rotated.":
        'Das Programm enthält ein Rastermuster oder ein Achsen drehen. Ein Raster läuft immer entlang X und Y und die Winkel der Achsen drehen sich nicht mit dem Programm, daher kann es nicht gedreht werden.',
    'Save Program':
        'Programm speichern',
    'Could not save {file}:\n{error}':
        '{file} konnte nicht gespeichert werden:\n{error}',
    '✓  Saved {file} at {time}':
        '✓  {file} um {time} gespeichert',
    'Unsaved Changes':
        'Ungespeicherte Änderungen',
    "{name} has changes that aren't saved. Save them?":
        '{name} hat Änderungen, die nicht gespeichert sind. Speichern?',
    'Browse...':
        'Durchsuchen...',
    'Open Program':
        'Programm öffnen',
    'New Program':
        'Neues Programm',
    'Could not create {file}:\n{error}':
        '{file} konnte nicht angelegt werden:\n{error}',
    'Error: ':
        'Fehler: ',
    '**Turned off, the machine skips it** (tick it in the list to turn it on). ':
        '**Ausgeschaltet, die Maschine überspringt ihn** (setze das Häkchen in der Liste, um ihn einzuschalten). ',
    'Shift in X':
        'Verschiebung in X',
    'Shift in Y':
        'Verschiebung in Y',
    'Shift in Z':
        'Verschiebung in Z',
    'Rotation Angle':
        'Drehwinkel',
    'Rotate around Start':
        'Um Start drehen',
    'Error':
        'Fehler',
    'Failed to open file:\n{error}':
        'Datei konnte nicht geöffnet werden:\n{error}',
    'The connection to the machine was lost.':
        'Die Verbindung zur Maschine ist abgebrochen.',
    'Not connected to the machine.':
        'Nicht mit der Maschine verbunden.',
    'Uploaded {file} and started it.':
        '{file} hochgeladen und gestartet.',
    'Uploaded {file}.':
        '{file} hochgeladen.',
    'Upload of {file} failed: {error}':
        'Hochladen von {file} fehlgeschlagen: {error}',
    'Blue':
        'Blau',
    'Light':
        'Hell',
    'Dark':
        'Dunkel',
    'Language':
        'Sprache',
    'The raw part, in 2D and 3D':
        'Das Rohteil, in 2D und 3D',
    'Deep Floors':
        'Tiefe Böden',
    'The lowest milled floors in 3D, the heights between have colors between this and the stock':
        'Die tiefsten gefrästen Böden in 3D, die Höhen dazwischen haben Farben zwischen dieser und dem Rohteil',
    'Imported Part':
        'Importiertes Teil',
    'The finished part of a STEP import in 3D, drawn translucent':
        'Das fertige Teil eines STEP-Imports in 3D, durchscheinend gezeichnet',
    'Selected Cycle':
        'Gewählter Zyklus',
    'What the selected cycles mill in 3D. In 2D every cycle has its own color, the selected one is stronger':
        'Was die gewählten Zyklen in 3D fräsen. In 2D hat jeder Zyklus seine eigene Farbe, der gewählte ist kräftiger',
    'Cycle under the Mouse':
        'Zyklus unter der Maus',
    'The cycle under the mouse in the cycle list or a 2D view':
        'Der Zyklus unter der Maus in der Zyklenliste oder einer 2D-Ansicht',
    'Turned Cycles':
        'Gedrehte Zyklen',
    'Cycles milled with the rotary axes turned, in 2D':
        'Zyklen, die mit gedrehten Drehachsen gefräst werden, in 2D',
    'Import Lines':
        'Linien des Imports',
    'The lines of a DXF drawing and the edges of a STEP part':
        'Die Linien einer DXF-Zeichnung und die Kanten eines STEP-Teils',
    'Chosen Contours':
        'Gewählte Konturen',
    'The contours chosen in an import':
        'Die in einem Import gewählten Konturen',
    'The tool in the simulation and on the Machine page':
        'Das Werkzeug in der Simulation und auf der Seite Maschine',
    'Collision':
        'Kollision',
    'The tool and the parts of the machine while they collide in the simulation':
        'Das Werkzeug und die Teile der Maschine, während sie in der Simulation kollidieren',
    'Cutting Moves':
        'Fräsbewegungen',
    'The moves of the simulation that cut':
        'Die Bewegungen der Simulation, die fräsen',
    'Plunging Moves':
        'Eintauchbewegungen',
    'The moves of the simulation that go down into the material':
        'Die Bewegungen der Simulation, die ins Material hinuntergehen',
    'Travel Moves':
        'Eilgangbewegungen',
    'The moves of the simulation above the material':
        'Die Bewegungen der Simulation über dem Material',
    'Background':
        'Hintergrund',
    'The background of the views':
        'Der Hintergrund der Ansichten',
    'The grid of the views':
        'Das Raster der Ansichten',
    'All to Default':
        'Alle auf Standard',
    'Colors of the Views':
        'Farben der Ansichten',
    'Default':
        'Standard',
    'Back to the color the app has for this':
        'Zurück zu der Farbe, die die App dafür vorgibt',
    'Zero Lines':
        'Nulllinien',
    'The lines through the zero of the program':
        'Die Linien durch den Nullpunkt des Programms',
    'Color Theme':
        'Farbschema',
    'Restart Now':
        'Jetzt neu starten',
    'Restart the app to apply the changes. Unsaved changes of the program can be saved first.':
        'Starte die App neu, um die Änderungen anzuwenden. Ungespeicherte Änderungen des Programms können zuerst gespeichert werden.',
    'Tool Data':
        'Werkzeugdaten',
    'Tool Geometry':
        'Werkzeuggeometrie',
    'New Tool':
        'Neues Werkzeug',
    'Modify Tool':
        'Werkzeug ändern',
    'Export to Machine':
        'An Maschine exportieren',
    'Import from Machine':
        'Von Maschine importieren',
    'Cutter: the cutter type of the catalog (Prepare > Cutters) clamped in this holder. Its geometry and its cutting data in the material of a program are written with every tool change.':
        'Fräser: der Fräsertyp aus dem Katalog (Vorbereiten > Fräser), der in diesem Halter gespannt ist. Seine Geometrie und seine Schnittdaten im Werkstoff eines Programms werden bei jedem Werkzeugwechsel geschrieben.',
    'No tools yet. Create one with "New Tool" and choose its cutter. The tools are stored separately from the programs, so every program uses the same tools.':
        'Noch keine Werkzeuge. Lege eines mit "Neues Werkzeug" an und wähle seinen Fräser. Die Werkzeuge werden getrennt von den Programmen gespeichert, so verwendet jedes Programm dieselben Werkzeuge.',
    'Tool {number}':
        'Werkzeug {number}',
    '(choose a cutter)':
        '(Fräser wählen)',
    'A value of the cutter **{cutter}**: a change here changes the cutter, so every tool with it ({tools}).':
        'Ein Wert des Fräsers **{cutter}**: eine Änderung hier ändert den Fräser, also jedes Werkzeug damit ({tools}).',
    'Tool {number} has no cutter yet, choose one. New cutters are made on the Cutters page.':
        'Werkzeug {number} hat noch keinen Fräser, wähle einen. Neue Fräser werden auf der Fräserseite angelegt.',
    '{material}: RPM {rpm}, feed {feed} mm/min':
        '{material}: Drehzahl {rpm}, Vorschub {feed} mm/min',
    'no material yet, add its cutting data on the Cutters page':
        'noch kein Werkstoff, lege seine Schnittdaten auf der Fräserseite an',
    'Tool {number}: **{cutter}**, D{diameter}, {flutes} flutes. Double-click the tool to change the geometry or cutting data of its cutter, click a value or its name for an explanation.\nCutting data: {materials}.':
        'Werkzeug {number}: **{cutter}**, D{diameter}, {flutes} Schneiden. Doppelklicke auf das Werkzeug, um Geometrie oder Schnittdaten seines Fräsers zu ändern, klicke auf einen Wert oder seinen Namen für eine Erklärung.\nSchnittdaten: {materials}.',
    'Open Cutter':
        'Fräser öffnen',
    'Change Number':
        'Nummer ändern',
    'Duplicate':
        'Duplizieren',
    'Tool {number} has no cutter yet, choose one first.':
        'Werkzeug {number} hat noch keinen Fräser, wähle zuerst einen.',
    'New Tool Number':
        'Neue Werkzeugnummer',
    'Tool {number} already exists. Swap the numbers of the two tools?':
        'Werkzeug {number} gibt es schon. Die Nummern der beiden Werkzeuge tauschen?',
    'Delete Tool':
        'Werkzeug löschen',
    'There are no materials yet, create one on the Materials page.':
        'Es gibt noch keine Werkstoffe, lege einen auf der Werkstoffseite an.',
    'There are no tools to export.':
        'Es gibt keine Werkzeuge zum Exportieren.',
    'Cutting data of which material?':
        'Schnittdaten welches Werkstoffs?',
    'Export Tools as G-Code':
        'Werkzeuge als G-Code exportieren',
    'G-Code Files (*.gcode);;All Files (*)':
        'G-Code-Dateien (*.gcode);;Alle Dateien (*)',
    'Exported {count} tools in {material} to {file}. Upload it to the machine and run it like a program, it stores the tools in the tool table. M6 T<n> selects one. Programs bring their tool data themselves, this is for using the tools by hand.':
        '{count} Werkzeuge in {material} nach {file} exportiert. Lade sie auf die Maschine hoch und führe sie wie ein Programm aus, sie speichert die Werkzeuge in der Werkzeugtabelle. M6 T<n> wählt eines. Programme bringen ihre Werkzeugdaten selbst mit, das hier ist für die Verwendung der Werkzeuge von Hand.',
    '**Not exported** (no cutter or no cutting data in {material}): {tools}':
        '**Nicht exportiert** (kein Fräser oder keine Schnittdaten in {material}): {tools}',
    'Import Tools (variables.cfg of the machine or a tools .gcode)':
        'Werkzeuge importieren (variables.cfg der Maschine oder eine Werkzeug-.gcode)',
    'Tool Files (*.cfg *.gcode);;All Files (*)':
        'Werkzeugdateien (*.cfg *.gcode);;Alle Dateien (*)',
    'Failed to read the tools:\n{error}':
        'Die Werkzeuge konnten nicht gelesen werden:\n{error}',
    'Import Tools':
        'Werkzeuge importieren',
    'The cutting data of the machine are for which material?\n(type a name for a new one)':
        'Für welchen Werkstoff gelten die Schnittdaten der Maschine?\n(Namen eintippen für einen neuen)',
    'Import {count} tools ({numbers})? Each one gets a cutter of the catalog with the same geometry (a new one if there is none) and its cutting data for {material}.':
        '{count} Werkzeuge importieren ({numbers})? Jedes bekommt einen Fräser aus dem Katalog mit derselben Geometrie (einen neuen, wenn es keinen gibt) und seine Schnittdaten für {material}.',
    'These tools already exist and get the cutter and length from the file (their names are kept): {tools}':
        'Diese Werkzeuge gibt es schon, sie bekommen Fräser und Länge aus der Datei (ihre Namen bleiben): {tools}',
    'All other tools of the CAM stay unchanged.':
        'Alle anderen Werkzeuge des CAM bleiben unverändert.',
    'Imported {count} tools from {file} with cutting data for {material}.':
        '{count} Werkzeuge aus {file} mit Schnittdaten für {material} importiert.',
    '\nThe **Settings** page chooses the language of the app, its color theme, how the views start and the default spindle speed.\n\n- **Language**: English or German. Texts without a translation are shown in English.\n- **Color Theme**: Blue, Light or Dark. The cycles keep their colors in every theme.\n- **Colors of the Views**: the colors of the stock, the imported part, the selected cycle, the tool, the moves of the simulation and more. Click a color to choose another one, **Default** brings back the one of the app. They apply right away and stay the same in every theme. In 2D every cycle keeps its own color, the selected one is drawn stronger.\n- Language and color theme are saved right away and **apply after a restart**. **Restart Now** in the bottom bar restarts the app, it asks to save the program first if it has unsaved changes.\n- **Visualization at the start**: whether the views of the Program and Machine pages start in **2D** or **3D**, and whether the 3D view starts with its grid. They apply the next time the app starts, the tabs and the Grid checkbox of a view still switch while working.\n- **Spindle Speed**: the speed the spindle input of the **Machine** page starts with, e.g. a low one for touching the part. It applies right away. The range comes from the machine data, without a choice it is the slowest speed.\n- Programs and the tool database are saved the same way in every language, a program can be opened in either.\n':
        '\nDie Seite **Einstellungen** wählt die Sprache der App, ihr Farbschema, wie die Ansichten starten und die Standarddrehzahl der Spindel.\n\n- **Sprache**: Englisch oder Deutsch. Texte ohne Übersetzung werden auf Englisch gezeigt.\n- **Farbschema**: Blau, Hell oder Dunkel. Die Zyklen behalten in jedem Farbschema ihre Farben.\n- **Farben der Ansichten**: die Farben von Rohteil, importiertem Teil, gewähltem Zyklus, Werkzeug, den Bewegungen der Simulation und mehr. Ein Klick auf eine Farbe wählt eine andere, **Standard** bringt die der App zurück. Sie gelten sofort und bleiben in jedem Farbschema gleich. In 2D behält jeder Zyklus seine eigene Farbe, der gewählte wird kräftiger gezeichnet.\n- Sprache und Farbschema werden sofort gespeichert und **gelten nach einem Neustart**. **Jetzt neu starten** in der unteren Leiste startet die App neu, bei ungespeicherten Änderungen fragt sie zuerst, ob das Programm gespeichert werden soll.\n- **Ansicht beim Start**: ob die Ansichten der Seiten Programm und Maschine in **2D** oder **3D** starten und ob die 3D-Ansicht mit ihrem Raster startet. Das gilt beim nächsten Start der App, die Reiter und das Häkchen Raster einer Ansicht schalten während der Arbeit weiterhin um.\n- **Spindeldrehzahl**: die Drehzahl, mit der die Spindeleingabe der Seite **Maschine** beginnt, z. B. eine kleine zum Antasten des Teils. Sie gilt sofort. Der Bereich kommt aus den Maschinendaten, ohne Auswahl ist es die kleinste Drehzahl.\n- Programme und die Werkzeugdatenbank werden in jeder Sprache gleich gespeichert, ein Programm lässt sich in beiden öffnen.\n',
    'Changes are saved right away. Language and color theme apply after a restart of the app, the visualization settings the next time the app starts.':
        'Änderungen werden sofort gespeichert. Sprache und Farbschema gelten nach einem Neustart der App, die Einstellungen der Ansicht beim nächsten Start.',
    'Machine page':
        'Seite Maschine',
    'Spindle Speed':
        'Spindeldrehzahl',
    'The speed the spindle input of the Machine page starts with, e.g. for touching the part. Its range comes from the machine data':
        'Die Drehzahl, mit der die Spindeleingabe der Seite Maschine beginnt, z. B. zum Antasten des Teils. Der Bereich kommt aus den Maschinendaten',
    'Visualization at the start':
        'Ansicht beim Start',
    'View':
        'Ansicht',
    '3D Grid':
        '3D-Raster',
    'Shown':
        'Anzeigen',
    'Hidden':
        'Ausblenden',
    'Simulate':
        'Simulieren',
    'Shows the moves of the program and plays them':
        'Zeigt die Bewegungen des Programms und spielt sie ab',
    'Simulated tool':
        'Simuliertes Werkzeug',
    'Start of the cycle, or the cycle before':
        'Anfang des Zyklus oder der vorherige Zyklus',
    'Play or pause':
        'Start oder Pause',
    'Next cycle':
        'Nächster Zyklus',
    'Calculated from the feeds at 100 %, without acceleration, tool changes and turning the rotary axes: the machine takes longer':
        'Aus den Vorschüben bei 100 % berechnet, ohne Beschleunigung, Werkzeugwechsel und das Drehen der Drehachsen: die Maschine braucht länger',
    'Speed of the simulation, 1x is as fast as the machine':
        'Tempo der Simulation, 1x ist so schnell wie die Maschine',
    'Play backwards or pause':
        'Rückwärts oder Pause',
    'Cutting':
        'Fräsen',
    'Plunging':
        'Eintauchen',
    'Travel':
        'Eilgang',
    'The views show the moves that have run, not the ones ahead':
        'Die Ansichten zeigen die ausgeführten Bewegungen, nicht die kommenden',
    'Not simulated: {count}':
        'Nicht simuliert: {count}',
    "The moves of these cycles can't be calculated:":
        'Die Bewegungen dieser Zyklen können nicht berechnet werden:',
    'The program has no moves to simulate':
        'Das Programm hat keine Bewegungen zum Simulieren',
    'Ticked: the views show the lines of the moves. Not ticked: only the tool, and in 3D the cut surface':
        'Angekreuzt: die Ansichten zeigen die Linien der Bewegungen. Nicht angekreuzt: nur das Werkzeug und in 3D die gefräste Oberfläche',
    '{name} is not a valid STL file':
        '{name} ist keine gültige STL-Datei',
    "The file {name} can't be read":
        'Die Datei {name} kann nicht gelesen werden',
    'Machine Model':
        'Maschinenmodell',
    'The 3D model of the machine: one **STL file per part that moves as one piece**. Attach each part to the part that carries it and choose the axis that moves it. The sliders below the view move the axes to check it.\nExport all STL files **in mm, Z up, from the same zero with every axis at 0**, then they fit together without placing them. Changes are saved right away.':
        'Das 3D-Modell der Maschine: eine **STL-Datei pro Teil, das sich als Ganzes bewegt**. Befestige jedes Teil an dem Teil, das es trägt, und wähle die Achse, die es bewegt. Die Regler unter der Ansicht bewegen die Achsen zum Prüfen.\nExportiere alle STL-Dateien **in mm, Z nach oben, vom gleichen Nullpunkt und mit jeder Achse auf 0**, dann passen sie ohne Platzieren zusammen. Änderungen werden sofort gespeichert.',
    '**Name** of the part in the list.':
        '**Name** des Teils in der Liste.',
    "**Attached to**: the part that carries this one and takes it along when it moves, e.g. the spindle head on the Z carriage. The frame isn't attached to anything.":
        '**Befestigt an**: das Teil, das dieses trägt und bei seinen Bewegungen mitnimmt, z. B. der Spindelkopf am Z-Schlitten. Das Gestell ist an nichts befestigt.',
    '**Moved by**: the axis that moves this part against the part it is attached to. A part that only goes along with another one is **Fixed**, e.g. a motor on a carriage.':
        '**Bewegt durch**: die Achse, die dieses Teil gegenüber dem Teil bewegt, an dem es befestigt ist. Ein Teil, das nur mit einem anderen mitgeht, ist **Fest**, z. B. ein Motor an einem Schlitten.',
    '**Direction**: where the part moves when the axis value gets larger, or the axis it turns around by the right hand rule. The arrow in the view shows it. **A table moves the opposite way of its axis**: if Y moves the table, choose -Y, for a table turned by A choose -X, by C -Z.':
        '**Richtung**: wohin sich das Teil bewegt, wenn der Achswert größer wird, oder die Achse, um die es nach der Rechte-Hand-Regel dreht. Der Pfeil in der Ansicht zeigt sie. **Ein Tisch bewegt sich entgegen seiner Achse**: Bewegt Y den Tisch, wähle -Y, für einen von A gedrehten Tisch -X, von C -Z.',
    "**Pivot**: a point on the axis the part turns around, measured from the zero of the part it is attached to, with every axis at 0. The position along the axis doesn't matter. The line in the view shows the axis.":
        '**Drehpunkt**: ein Punkt auf der Achse, um die das Teil dreht, gemessen vom Nullpunkt des Teils, an dem es befestigt ist, mit jeder Achse auf 0. Die Lage entlang der Achse spielt keine Rolle. Die Linie in der Ansicht zeigt die Achse.',
    '**Travel**: the smallest and largest value of this axis, the range of its slider. It belongs to the axis, so it is the same for every part the axis moves.':
        '**Verfahrweg**: der kleinste und größte Wert dieser Achse, der Bereich ihres Reglers. Er gehört zur Achse und ist darum für jedes Teil gleich, das sie bewegt.',
    "**Position**: where the zero of the STL file is, measured from the zero of the part it is attached to (from the machine zero if it isn't attached), with every axis at 0. The parts attached to this one are measured from here and move along. 0 for files exported from the same zero. Another part to attach it to keeps it in place and changes the numbers.":
        '**Position**: wo der Nullpunkt der STL-Datei liegt, gemessen vom Nullpunkt des Teils, an dem es befestigt ist (vom Maschinennullpunkt, wenn es nicht befestigt ist), mit jeder Achse auf 0. Die daran befestigten Teile werden von hier aus gemessen und bewegen sich mit. 0 für Dateien, die vom gleichen Nullpunkt exportiert wurden. Ein anderes Teil zum Befestigen lässt es an seinem Platz und ändert die Zahlen.',
    '**Rotation**: turns the STL file around its own zero by degrees around X, then Y, then Z, e.g. X = 90 for a file with Y up.':
        '**Drehung**: dreht die STL-Datei um ihren eigenen Nullpunkt, in Grad um X, dann Y, dann Z, z. B. X = 90 für eine Datei mit Y nach oben.',
    '**Color** of the part in the view. The selected part is orange.':
        '**Farbe** des Teils in der Ansicht. Das ausgewählte Teil ist orange.',
    '**Visible**: not ticked hides the part, to see what is behind it. The parts attached to it stay.':
        '**Sichtbar**: Nicht angekreuzt ist das Teil ausgeblendet, um zu sehen, was dahinter liegt. Die daran befestigten Teile bleiben.',
    'Add STL Files':
        'STL-Dateien hinzufügen',
    'All Axes to 0':
        'Alle Achsen auf 0',
    'Fit View':
        'Ansicht einpassen',
    '(no name)':
        '(ohne Name)',
    'STL Files (*.stl);;All Files (*)':
        'STL-Dateien (*.stl);;Alle Dateien (*)',
    'Replace STL File':
        'STL-Datei ersetzen',
    'Attached to':
        'Befestigt an',
    'Moved by':
        'Bewegt durch',
    'Visible':
        'Sichtbar',
    'Color':
        'Farbe',
    'Parts':
        'Teile',
    'Direction':
        'Richtung',
    '(nothing)':
        '(nichts)',
    "The saved model couldn't be read, it was kept as {name}":
        'Das gespeicherte Modell konnte nicht gelesen werden, es wurde als {name} behalten',
    'Delete {name}? The parts attached to it stay.':
        '{name} löschen? Die daran befestigten Teile bleiben.',
    'Fixed':
        'Fest',
    'Position {axis}':
        'Position {axis}',
    'Rotation {axis}':
        'Drehung {axis}',
    '{axis} Minimum':
        '{axis} Minimum',
    '{axis} Maximum':
        '{axis} Maximum',
    'Pivot {axis}':
        'Drehpunkt {axis}',
    'Edit Machine Model':
        'Maschinenmodell bearbeiten',
    'Configuration':
        'Konfiguration',
    'Save Configuration':
        'Konfiguration speichern',
    'Import Configuration':
        'Konfiguration importieren',
    'Machine Configurations (*.zip)':
        'Maschinenkonfigurationen (*.zip)',
    'Imported {name}':
        '{name} importiert',
    'Saved {name}':
        '{name} gespeichert',
    'The import replaces the current machine model. Save it as a configuration first?':
        'Der Import ersetzt das aktuelle Maschinenmodell. Es vorher als Konfiguration speichern?',
    'These STL files are missing: {files}':
        'Diese STL-Dateien fehlen: {files}',
    '{name} is not a valid machine configuration':
        '{name} ist keine gültige Maschinenkonfiguration',
    'Add STL':
        'STL hinzufügen',
    'Back':
        'Zurück',
    'Look straight at the {plane} plane':
        'Gerade auf die {plane}-Ebene schauen',
    'Perspective':
        'Perspektive',
    'Ticked: what is further away is smaller. Not ticked: everything has the same scale, parallel edges stay parallel':
        'Angekreuzt: Was weiter weg ist, ist kleiner. Nicht angekreuzt: Alles hat den gleichen Maßstab, parallele Kanten bleiben parallel',
    'Choose in the machine model which part carries the tool and which one the workpiece':
        'Wähle im Maschinenmodell, welches Teil das Werkzeug und welches das Werkstück trägt',
    'X, Y and Z of the machine model have to move the tool against the workpiece, each in another direction':
        'X, Y und Z des Maschinenmodells müssen das Werkzeug gegen das Werkstück bewegen, jede in eine andere Richtung',
    "the rotary axes of the machine model can't turn like this":
        'die Drehachsen des Maschinenmodells können nicht so drehen',
    'past the travel of {axes}':
        'außerhalb des Verfahrwegs von {axes}',
    'Carries':
        'Trägt',
    'Spindle Nose {axis}':
        'Spindelnase {axis}',
    'Workpiece {axis}':
        'Werkstück {axis}',
    'Workpiece':
        'Werkstück',
    "Doesn't fit on the machine: {count}":
        'Passt nicht auf die Maschine: {count}',
    '**Carries**: for the simulation, choose the part that holds the **tool** (the spindle) and the one the **workpiece** is on (the table). Each is on one part only. The crosses in the view show where.':
        '**Trägt**: Wähle für die Simulation das Teil, das das **Werkzeug** hält (die Spindel), und das, auf dem das **Werkstück** liegt (den Tisch). Beides gibt es nur an einem Teil. Die Kreuze in der Ansicht zeigen, wo.',
    '**Tool / Workpiece**: the point measured from the zero of the part it is attached to, with every axis at 0. For the tool the **spindle nose**, where the length of a tool is 0. For the workpiece the point on the table **under the middle of the stock**.':
        '**Werkzeug / Werkstück**: der Punkt, gemessen vom Nullpunkt des Teils, an dem es befestigt ist, mit jeder Achse auf 0. Beim Werkzeug die **Spindelnase**, wo die Länge eines Werkzeugs 0 ist. Beim Werkstück der Punkt auf dem Tisch **unter der Mitte des Rohteils**.',
    'Ticked: the 3D view shows the machine model with the workpiece on its table, and the axes are checked against their travel':
        'Angekreuzt: Die 3D-Ansicht zeigt das Maschinenmodell mit dem Werkstück auf dem Tisch, und die Achsen werden gegen ihren Verfahrweg geprüft',
    'Axis positions of the machine model, red past their travel. They depend on where the model has the workpiece, the real machine uses its own zero':
        'Achspositionen des Maschinenmodells, rot außerhalb ihres Verfahrwegs. Sie hängen davon ab, wo das Werkstück im Modell liegt, die echte Maschine verwendet ihren eigenen Nullpunkt',
    'Center on Table':
        'Mitte auf Tisch',
    'Datum X':
        'Nullpunkt X',
    'Datum Y':
        'Nullpunkt Y',
    'Datum Z':
        'Nullpunkt Z',
    'Center on Table: the stock stands **with the middle of its underside on the workpiece point** of the machine model (Settings > Edit Machine Model), Datum X, Y and Z show where the zero is then. **Typing a datum switches it off** and places the part there. Only for the simulation.':
        'Mitte auf Tisch: Das Rohteil steht **mit der Mitte seiner Unterseite auf dem Werkstückpunkt** des Maschinenmodells (Einstellungen > Maschinenmodell bearbeiten), Nullpunkt X, Y und Z zeigen, wo der Nullpunkt dann ist. **Einen Nullpunkt einzugeben schaltet es aus** und platziert das Teil dort. Nur für die Simulation.',
    "Datum Z: height of the **workpiece zero above the workpiece point of the machine model**, usually the table. **With the zero on top of the stock it is the thickness of the stock** (plus what lies under it), 0 puts the zero on the table. Only for the simulation, **it isn't sent to the machine**.":
        'Nullpunkt Z: Höhe des **Werkstücknullpunkts über dem Werkstückpunkt des Maschinenmodells**, meist dem Tisch. **Mit dem Nullpunkt oben auf dem Rohteil ist es die Dicke des Rohteils** (plus was darunter liegt), 0 legt den Nullpunkt auf den Tisch. Nur für die Simulation, **er wird nicht an die Maschine gesendet**.',
    'On the machine model this is the machine coordinate X {x}, Y {y}, Z {z} (without the length of the tool).':
        'Am Maschinenmodell ist das die Maschinenkoordinate X {x}, Y {y}, Z {z} (ohne die Länge des Werkzeugs).',
    "Datum X: where the **workpiece zero** is on the machine, measured in X **from the workpiece point of the machine model** on the table. Only for the simulation, **it isn't sent to the machine**.":
        'Nullpunkt X: wo der **Werkstücknullpunkt** auf der Maschine liegt, in X gemessen **vom Werkstückpunkt des Maschinenmodells** auf dem Tisch. Nur für die Simulation, **er wird nicht an die Maschine gesendet**.',
    "Datum Y: where the **workpiece zero** is on the machine, measured in Y **from the workpiece point of the machine model** on the table. Only for the simulation, **it isn't sent to the machine**.":
        'Nullpunkt Y: wo der **Werkstücknullpunkt** auf der Maschine liegt, in Y gemessen **vom Werkstückpunkt des Maschinenmodells** auf dem Tisch. Nur für die Simulation, **er wird nicht an die Maschine gesendet**.',
    'Ticked: the 3D view shows the machine model at the position of the machine, with the part at its active work zero':
        'Angekreuzt: Die 3D-Ansicht zeigt das Maschinenmodell an der Position der Maschine, mit dem Teil an ihrem aktiven Nullpunkt',
    'Travel move into the material':
        'Eilgang ins Material',
    'the stock':
        'das Rohteil',
    'the tool':
        'das Werkzeug',
    '{first} collides with {second}':
        '{first} kollidiert mit {second}',
    'The shank of the tool touches the material, the cut is deeper than the cutter length':
        'Der Schaft des Werkzeugs berührt das Material, der Schnitt ist tiefer als die Schneidenlänge',
    '{first} collides with {second} while the rotary axes turn':
        '{first} kollidiert mit {second}, während die Drehachsen drehen',
    'Collisions: {count}':
        'Kollisionen: {count}',
    'The moves are checked for collisions of the tool with the material and of the parts of the machine model':
        'Die Bewegungen werden auf Kollisionen des Werkzeugs mit dem Material und der Teile des Maschinenmodells geprüft',
    'and {count} more':
        'und {count} weitere',
    'Click: the next collision':
        'Klick: die nächste Kollision',
    'Checking for collisions…':
        'Prüfe auf Kollisionen…',
    "The rotary axes can't be turned in a pattern, move this cycle out of it.":
        'Die Drehachsen können in einem Muster nicht gedreht werden, verschiebe diesen Zyklus heraus.',
    'The pattern is empty: add a cycle while it is selected, or move the cycle below it into it (right-click, Into Pattern above).':
        'Das Muster ist leer: füge einen Zyklus hinzu, während es ausgewählt ist, oder verschiebe den Zyklus darunter hinein (Rechtsklick, Ins Muster darüber).',
    'Move the selected cycles into the pattern above, out of their pattern':
        'Die ausgewählten Zyklen ins Muster darüber, aus ihrem Muster verschieben',
    'There is no pattern right above the cycle.':
        'Direkt über dem Zyklus ist kein Muster.',
    'Repeat the selected Cycles':
        'Die ausgewählten Zyklen wiederholen',
    'Into Pattern above':
        'Ins Muster darüber',
    'Out of Pattern':
        'Aus dem Muster',
    'Repeat with Pattern':
        'Mit Muster wiederholen',
    'Rotary Pattern':
        'Drehmuster',
    'Rotary Axis':
        'Drehachse',
    'Center Z':
        'Mittelpunkt Z',
    'A (around X)':
        'A (um X)',
    'C (around Z)':
        'C (um Z)',
    'Repeats the cycles in it (indented below it in the list) on several sides of the part: **it turns the rotary axis for each copy and runs all cycles in it there** before it turns on, tool changes too. **They are the first copy**, in the position the part has before the pattern. At the end the axis turns back.':
        'Wiederholt die Zyklen darin (in der Liste eingerückt darunter) auf mehreren Seiten des Teils: **es dreht die Drehachse für jede Kopie und führt dort alle Zyklen darin aus**, bevor es weiterdreht, auch Werkzeugwechsel. **Sie sind die erste Kopie**, in der Lage, die das Teil vor dem Muster hat. Am Ende dreht die Achse zurück.',
    'A point on the line the copies turn around, usually the middle of the part, **in the original work coordinates** (all axes at 0). C only uses X and Y of it, A only Y and Z.':
        'Ein Punkt auf der Linie, um die die Kopien drehen, meistens die Mitte des Teils, **in den ursprünglichen Werkstückkoordinaten** (alle Achsen auf 0). C verwendet davon nur X und Y, A nur Y und Z.',
    'Rotary Axis: the table axis that turns between the copies. **C turns around Z of the part, A around X** (with C turned before, around the direction the table then has along X).':
        'Drehachse: die Tischachse, die zwischen den Kopien dreht. **C dreht um Z des Teils, A um X** (wenn vorher C gedreht wurde, um die Richtung, die der Tisch dann entlang X hat).',
    'Count: number of copies **including the first one**, 1 to {maximum}.':
        'Anzahl: Anzahl der Kopien **mit der ersten**, 1 bis {maximum}.',
    'Segment Angle: part of the turn the copies are spread over, the angle of the axis increases from copy to copy, negative decreases it. **360 spreads them evenly over the full turn**, 4 copies are 90 degrees apart. Less puts the first and the last copy at the two ends of the segment, e.g. 3 copies over 90 are at 0, 45 and 90 degrees. **The axis has to reach these angles.**':
        'Segmentwinkel: Teil der Drehung, über den die Kopien verteilt werden, der Winkel der Achse nimmt von Kopie zu Kopie zu, negativ nimmt er ab. **360 verteilt sie gleichmäßig über die ganze Drehung**, 4 Kopien liegen 90 Grad auseinander. Weniger setzt die erste und die letzte Kopie an die beiden Enden des Segments, z. B. liegen 3 Kopien über 90 bei 0, 45 und 90 Grad. **Die Achse muss diese Winkel erreichen.**',
    'Count ({count}) must be at most {maximum}.':
        'Die Anzahl ({count}) darf höchstens {maximum} sein.',
    'The rotary axis must be A or C.':
        'Die Drehachse muss A oder C sein.',
    "A Rotary Pattern can't be in another pattern, move it out of it.":
        'Ein Drehmuster kann nicht in einem anderen Muster sein, verschiebe es heraus.',
    'Z End Position':
        'Z-Endposition',
    'Overtravel at Start: the cut begins this far **before Start**, on the line through Start and End, with the floor continued at its slope. 0: it begins at Start.':
        'Überlauf am Start: der Schnitt beginnt so weit **vor Start**, auf der Linie durch Start und Ende, mit dem Boden in seiner Neigung verlängert. 0: er beginnt bei Start.',
    'Overtravel at End: the cut goes on this far **past End**, on the line through Start and End, with the floor continued at its slope. 0: it ends at End.':
        'Überlauf am Ende: der Schnitt geht so weit **über Ende** hinaus weiter, auf der Linie durch Start und Ende, mit dem Boden in seiner Neigung verlängert. 0: er endet bei Ende.',
    'Z End Position: height of the floor at End, it runs straight from Z Position at Start to it, each pass parallel to it with Stock in Z above it everywhere. **It follows Z Position until you give it another value**, then the floor is flat again only if both are equal.':
        'Z-Endposition: Höhe des Bodens am Ende, er verläuft gerade von der Z-Position am Start dorthin, jeder Durchgang parallel dazu mit Material in Z überall darüber. **Sie folgt der Z-Position, bis du ihr einen anderen Wert gibst**, danach ist der Boden nur wieder flach, wenn beide gleich sind.',
    'A copy of the Rotary Pattern turns all axes back to 0, where the machine uses the original zero. The CAM moves its cycles there, but not free G-code. Change the angles so that no copy has all of them at 0, or move this cycle out of the pattern.':
        'Eine Kopie des Drehmusters dreht alle Achsen zurück auf 0, wo die Maschine den ursprünglichen Nullpunkt verwendet. Das CAM verschiebt seine Zyklen dorthin, aber keinen freien G-Code. Ändere die Winkel, sodass keine Kopie alle auf 0 hat, oder verschiebe diesen Zyklus aus dem Muster.',
    'Shape':
        'Form',
    'Block':
        'Quader',
    'Cylinder along X':
        'Zylinder entlang X',
    'Cylinder along Y':
        'Zylinder entlang Y',
    'Cylinder along Z':
        'Zylinder entlang Z',
    'Shape: a block, or a round bar along X, Y or Z. **A cylinder fills the box of the values below**: its diameter is the size across its axis, the two sizes across it change together, and its length is the size along it. With Size from Cycles the cylinder goes around the box of the cycles.':
        'Form: ein Quader oder eine Rundstange entlang X, Y oder Z. **Ein Zylinder füllt den Quader der Werte unten**: sein Durchmesser ist die Größe quer zu seiner Achse, die beiden Größen quer dazu ändern sich zusammen, und seine Länge ist die Größe entlang der Achse. Mit Größe aus Zyklen geht der Zylinder um den Quader der Zyklen herum.',
    'The shape must be one of the list.':
        'Die Form muss eine aus der Liste sein.',
    'Klipper (SimpleCAM macros)':
        'Klipper (SimpleCAM-Makros)',
    'The same job the Machine page sends, as a file. **It needs the macros of SimpleCAM** on the machine (folder Macros), and is the only format with rotary axes.':
        'Derselbe Job, den die Seite Maschine sendet, als Datei. **Er braucht die Makros von SimpleCAM** auf der Maschine (Ordner Macros) und ist das einzige Format mit Drehachsen.',
    'GRBL 1.1 and controllers based on it (hobby routers with an Arduino, FluidNC, grblHAL). **GRBL has no tool change**: with one file per tool you change the tool and set Z zero between the files. In one file the program has M6, which your sender has to handle.':
        'GRBL 1.1 und darauf aufbauende Steuerungen (Hobbyfräsen mit Arduino, FluidNC, grblHAL). **GRBL hat keinen Werkzeugwechsel**: Mit einer Datei pro Werkzeug wechselst du zwischen den Dateien das Werkzeug und setzt Z null. In einer einzigen Datei steht M6 im Programm, das muss dein Sender verarbeiten.',
    'LinuxCNC. **Tool lengths come from its tool table** (G43 after each tool change), with the same T numbers as in the program.':
        'LinuxCNC. **Die Werkzeuglängen kommen aus seiner Werkzeugtabelle** (G43 nach jedem Werkzeugwechsel), mit denselben T-Nummern wie im Programm.',
    'Mach3. **Tool lengths come from its tool table** (G43 after each tool change), with the same T numbers as in the program. Waiting times are in seconds: "G04 Dwell in ms" in the general config of Mach3 must be off.':
        'Mach3. **Die Werkzeuglängen kommen aus seiner Werkzeugtabelle** (G43 nach jedem Werkzeugwechsel), mit denselben T-Nummern wie im Programm. Wartezeiten sind in Sekunden: "G04 Dwell in ms" in der allgemeinen Konfiguration von Mach3 muss aus sein.',
    'Fanuc, Haas and similar industrial controls. **Tool lengths come from the offset table** (G43 with H = tool number). The machine goes to its Z home (G28) before each tool change and at the end. The program number is O0001.':
        'Fanuc, Haas und ähnliche Industriesteuerungen. **Die Werkzeuglängen kommen aus der Korrekturtabelle** (G43 mit H = Werkzeugnummer). Die Maschine fährt vor jedem Werkzeugwechsel und am Ende auf ihren Z-Referenzpunkt (G28). Die Programmnummer ist O0001.',
    'Marlin on a printer or router with a spindle. The firmware needs arcs (ARC_SUPPORT) and the spindle commands M3/M5 **with the speed in RPM**. There is one file per tool, change the tool and set Z zero between them.':
        'Marlin auf einem Drucker oder einer Fräse mit Spindel. Die Firmware braucht Bögen (ARC_SUPPORT) und die Spindelbefehle M3/M5 **mit der Drehzahl in U/min**. Es gibt eine Datei pro Werkzeug, dazwischen das Werkzeug wechseln und Z null setzen.',
    'The program has no cycle that mills.':
        'Das Programm hat keinen Zyklus, der fräst.',
    '{cycle}: free G-code is written unchanged, check that the controller knows it.':
        '{cycle}: Freier G-Code wird unverändert geschrieben, prüfe, ob die Steuerung ihn kennt.',
    "{cycle}: the rotary axes only work with the Klipper macros of SimpleCAM, this format can't turn them.":
        '{cycle}: Die Drehachsen funktionieren nur mit den Klipper-Makros von SimpleCAM, dieses Format kann sie nicht drehen.',
    'Export G-Code':
        'G-Code exportieren',
    'Format':
        'Format',
    'Clearance Height':
        'Sicherheitshöhe',
    'Z in program coordinates above the stock and all clamps. The tool goes there at the start, before and after a tool change and at the end.':
        'Z in Programmkoordinaten über dem Material und allen Spannmitteln. Das Werkzeug fährt am Start, vor und nach einem Werkzeugwechsel und am Ende dorthin.',
    'Max. Spindle Speed':
        'Max. Spindeldrehzahl',
    'RPM of the spindle of this machine. A cycle that needs more runs at this speed, with its feeds reduced by the same factor.':
        'U/min der Spindel dieser Maschine. Ein Zyklus, der mehr braucht, läuft mit dieser Drehzahl, seine Vorschübe werden um denselben Faktor verringert.',
    'One File per Tool':
        'Eine Datei pro Werkzeug',
    'A new file at every tool change, numbered in the order to run them.':
        'Eine neue Datei bei jedem Werkzeugwechsel, nummeriert in der Reihenfolge, in der sie laufen.',
    'Export':
        'Export',
    'All Files (*)':
        'Alle Dateien (*)',
    'The Clearance Height must be above 0.':
        'Die Sicherheitshöhe muss über 0 sein.',
    'The Max. Spindle Speed must be at least 1.':
        'Die max. Spindeldrehzahl muss mindestens 1 sein.',
    'The program uses the work zero the machine has when it starts.':
        'Das Programm verwendet den Nullpunkt, den die Maschine beim Start hat.',
    '**Check the file before running it on a machine for the first time.**':
        '**Prüfe die Datei, bevor sie zum ersten Mal auf einer Maschine läuft.**',
    'The program loads the work zero saved on the machine as Datum {number}.':
        'Das Programm lädt den auf der Maschine gespeicherten Nullpunkt {number}.',
    'Current one':
        'Aktueller',
    'Datum {number}':
        'Nullpunkt {number}',
    'Work Zero: the zero the machine uses for this operation. **Datum 1, 2, ... is a zero saved on the machine**, the job loads it before it moves. Save it once the part is clamped: on the Machine page set X, Y and Z to 0 at the zero of the part, then press Save beside that Datum number. So every operation can have its own part and zero. **Current one: the zero the machine has when the job starts.**':
        'Werkstücknullpunkt: der Nullpunkt, den die Maschine für diese Aufspannung verwendet. **Nullpunkt 1, 2, ... ist auf der Maschine gespeichert**, der Auftrag lädt ihn, bevor er etwas bewegt. Speichere ihn, sobald das Teil gespannt ist: Setze auf der Seite Maschine X, Y und Z am Nullpunkt des Teils auf 0, dann drücke Speichern neben dieser Nullpunktnummer. So kann jede Aufspannung ihr eigenes Teil und ihren eigenen Nullpunkt haben. **Aktueller: der Nullpunkt, den die Maschine beim Start des Auftrags hat.**',
    'The work zero must be one of the list.':
        'Der Werkstücknullpunkt muss einer aus der Liste sein.',
    "Datum {number} of the Stock is a zero saved on the Klipper machine, this format doesn't load it: set the zero yourself before the start.":
        'Nullpunkt {number} des Rohteils ist auf der Klipper-Maschine gespeichert, dieses Format lädt ihn nicht: Setze den Nullpunkt vor dem Start selbst.',
    "{stock} uses Datum {number}, which isn't saved on the machine yet. Set X, Y and Z to 0 at the zero of the part, then press Save beside Datum {number} on the right.":
        '{stock} verwendet Nullpunkt {number}, der noch nicht auf der Maschine gespeichert ist. Setze X, Y und Z am Nullpunkt des Teils auf 0, dann drücke rechts Speichern neben Nullpunkt {number}.',
    'Loads the work zero Datum {number}: machine coordinates X{x} Y{y} Z{z}.':
        'Lädt den gespeicherten Nullpunkt {number}: Maschinenkoordinaten X{x} Y{y} Z{z}.',
    'The part for operation {number} has to be clamped at this zero.':
        'Das Teil für Aufspannung {number} muss an diesem Nullpunkt gespannt sein.',
    'Replace these files?':
        'Diese Dateien ersetzen?',
    '✓  Exported {files}':
        '✓  {files} exportiert',
    'Export G-code':
        'G-Code exportieren',
    'Cutting Speed in m/min, gives the RPM, within the range of the spindle in the machine data (Settings).':
        'Schnittgeschwindigkeit in m/min, ergibt die Drehzahl, im Bereich der Spindel in den Maschinendaten (Einstellungen).',
    'RPM: calculated like the machine does: cutting speed × 1000 / (π × diameter), within the range of the spindle in the machine data (Settings).':
        'Drehzahl: berechnet wie auf der Maschine: Schnittgeschwindigkeit × 1000 / (π × Durchmesser), im Bereich der Spindel in den Maschinendaten (Einstellungen).',
    '\n**Export** in the bottom bar of the Program page writes the program as a G-code file for other machines. The moves are the ones of the simulation. The Machine page works only with Klipper.\n\n- **Format**: Klipper (the job of the Machine page as a file, it needs the macros of SimpleCAM), GRBL, LinuxCNC, Mach3, Fanuc / Haas or Marlin. The dialog says what each one needs.\n- **Clearance Height**: a Z above the stock and all clamps. The tool goes there at the start, before and after a tool change and at the end. **Set the work zero before the start**, the file uses the one the machine has.\n- **Max. Spindle Speed**: a cycle that needs more runs at this speed, with its feeds reduced by the same factor. It starts at the maximum of the machine data. The minimum spindle speed comes from there too, so set it for the machine you export for.\n- **One File per Tool**: for machines without a tool change. Run the files in the order of their numbers, change the tool and set Z zero between them.\n- LinuxCNC, Mach3 and Fanuc / Haas take **the tool lengths from the table of the controller**, not from the tools of the app. The T numbers have to match.\n- **Rotary axes** (Rotate Axes, Rotary Pattern) only work in the Klipper format. Custom G-code is written unchanged.\n- Cycles with errors are refused. The options are remembered for each format.\n- **Check the file before running it on a machine for the first time**, in the preview of its controller and with the tool above the part.\n':
        '\n**Export** in der unteren Leiste der Seite Programm schreibt das Programm als G-Code-Datei für andere Maschinen. Die Bewegungen sind die der Simulation. Die Seite Maschine funktioniert nur mit Klipper.\n\n- **Format**: Klipper (der Job der Seite Maschine als Datei, er braucht die Makros von SimpleCAM), GRBL, LinuxCNC, Mach3, Fanuc / Haas oder Marlin. Der Dialog sagt, was jedes braucht.\n- **Sicherheitshöhe**: ein Z über dem Material und allen Spannmitteln. Das Werkzeug fährt am Start, vor und nach einem Werkzeugwechsel und am Ende dorthin. **Setze den Nullpunkt vor dem Start**, die Datei verwendet den der Maschine.\n- **Max. Spindeldrehzahl**: Ein Zyklus, der mehr braucht, läuft mit dieser Drehzahl, seine Vorschübe werden um denselben Faktor verringert. Sie beginnt beim Maximum der Maschinendaten. Die kleinste Drehzahl kommt auch von dort, stelle sie also für die Maschine ein, für die du exportierst.\n- **Eine Datei pro Werkzeug**: für Maschinen ohne Werkzeugwechsel. Lass die Dateien in der Reihenfolge ihrer Nummern laufen, wechsle dazwischen das Werkzeug und setze Z null.\n- LinuxCNC, Mach3 und Fanuc / Haas nehmen **die Werkzeuglängen aus der Tabelle der Steuerung**, nicht aus den Werkzeugen der App. Die T-Nummern müssen übereinstimmen.\n- **Drehachsen** (Achsen drehen, Drehmuster) funktionieren nur im Format Klipper. Eigener G-Code wird unverändert geschrieben.\n- Zyklen mit Fehlern werden abgelehnt. Die Optionen werden für jedes Format gemerkt.\n- **Prüfe die Datei, bevor sie zum ersten Mal auf einer Maschine läuft**, in der Vorschau der Steuerung und mit dem Werkzeug über dem Teil.\n',
    '**Machine Data**: what the spindle and the axes can do. The programs use it for the RPM, the feeds and the time of the simulation, **also without a 3D model**. Changes are saved right away.':
        '**Maschinendaten**: was die Spindel und die Achsen können. Die Programme verwenden sie für die Drehzahl, die Vorschübe und die Zeit der Simulation, **auch ohne 3D-Modell**. Änderungen werden sofort gespeichert.',
    '**Spindle Speed**: the slowest and fastest RPM of the spindle. A tool whose cutting speed needs another one runs at the limit, its feeds follow the RPM. **The Klipper macros Set_Spindle_RPM and Tool have limits of their own (3500 and 25000), change them too**: below its minimum Set_Spindle_RPM turns the spindle off.':
        '**Spindeldrehzahl**: die kleinste und größte Drehzahl der Spindel in U/min. Ein Werkzeug, dessen Schnittgeschwindigkeit eine andere braucht, läuft an der Grenze, seine Vorschübe folgen der Drehzahl. **Die Klipper-Makros Set_Spindle_RPM und Tool haben eigene Grenzen (3500 und 25000), ändere sie auch**: unter seinem Minimum schaltet Set_Spindle_RPM die Spindel aus.',
    '**Max. Velocity** of the axis in mm/min (Klipper has mm/s: times 60, max_velocity and max_z_velocity in printer.cfg). Moves in the job and the simulation are slowed down so that no axis has to be faster. **Travel moves run at 15000 mm/min at most.** With B turned the limits stay with the axes of the machine.':
        '**Max. Geschwindigkeit** der Achse in mm/min (Klipper hat mm/s: mal 60, max_velocity und max_z_velocity in printer.cfg). Bewegungen im Job und in der Simulation werden so verlangsamt, dass keine Achse schneller sein muss. **Eilbewegungen laufen mit höchstens 15000 mm/min.** Mit gedrehtem B bleiben die Grenzen bei den Achsen der Maschine.',
    'Machine Data':
        'Maschinendaten',
    'Min. Spindle Speed':
        'Min. Spindeldrehzahl',
    'Max. Velocity {axis}':
        'Max. Geschwindigkeit {axis}',
    '\n## 2D views\nThe top view (XY) and the side view (XZ) show the cycles over the gray stock, the selected one stronger.\n\n- **Mouse wheel**: zoom on the cursor. **Drag**: move the view.\n- **Click** a cycle to select it. The cycle under the mouse is outlined in orange in the views and in the list.\n- **Show all cycles** ticked: the whole program. Not ticked: the cycles up to the selected one, to step through the program.\n\n## Handles\nThe selected cycle has handles in the 2D views.\n- **Square handles** are positions: drag one to move that point. **Shift** moves the whole cycle.\n- **Round handles** are sizes: a diameter, a width or the stock beside a wall. They move only along their direction.\n- In the side view the handles are the floor (Z) and the top of the material. **Shift** moves both.\n- A cycle after **Rotate Axes** has handles too, where they lie on the part. A view only shows a handle that moves in its plane: tilted with B, the XY view moves the program Y of a point and the XZ view its program X, the floor and the top move along the tool.\n- The handles snap to the points of other cycles, the stock corners, the zero and the grid. **Alt** turns snapping off, **Esc** cancels the drag. Each drag is one undo step.\n\n## 3D view\nThe **3D** tab shows the part after the selected cycle (or all cycles), with the finished shapes, not the tool paths. Where the selected cycle would mill **in the air** (beside or above the stock, or where a cycle before it already milled) it is shown translucent.\n- **Left mouse** rotates, **middle mouse** or **Ctrl + left mouse** moves, the **wheel** zooms on the cursor.\n- **Grid** shows or hides the grid and the axes.\n- **XY**, **XZ** and **YZ** in the corner of the view look straight at that plane. **Perspective** not ticked shows everything in the same scale, also what is further away, for exact views.\n\n## Simulation\n**Simulate** shows the moves of the whole program in the 2D and 3D views and plays them with the tool. They are the same moves the machine gets.\n- The player below the views has play, play backwards and pause, the cycle before and after, the time and the speed (1x is as fast as the machine). Click or drag the time to go there. The markers in the color of the cycles show **when each cycle starts**: the tooltip of the mark below names the cycle, a click on it goes there.\n- The colors show **cutting**, **plunging** and **travel** moves. Only the moves that have run are shown, not the ones ahead. The running cycle is green in the list, and **the 3D view cuts the stock as the tool moves**: what is left in corners or cut beside the shape of a cycle shows up there.\n- **Path** shows or hides the lines of the moves, without them the cut surface is easier to see.\n- It also cuts the cycles after **Rotate Axes**, from up to 8 directions. The part stays still and the tool tilts. A **Rotary Pattern with more than 4 copies** in different tool directions (e.g. tilted with B) isn\'t cut along its moves: **each copy shows its finished shape** when it starts, and its moves aren\'t checked for collisions with the material.\n- With a **machine model** (Settings > Edit Machine Model) the 3D view shows the machine too: it stands still, and the workpiece moves with its table. The row below shows the positions of its axes, **red past their travel**, and "Doesn\'t fit on the machine" counts the cycles that go past it. **Datum X, Y and Z of the Stock** place the part on the machine: where the workpiece zero is, measured from the workpiece point of the model on the table. With the zero on top of the stock, Datum Z is the thickness of the stock. With **Center on Table** the stock stands with its middle on the workpiece point. **The datum is only for the simulation, the real machine uses its own zero**. **Machine** shows or hides it, a part that hides the view can be turned off in the editor (Visible).\n- **Collisions** are checked in the background after every change: travel moves into the material, the shank of the tool where a cut is deeper than the cutter length (with a shank thicker than the cutter), and with a machine model its parts against each other, against the tool and against the stock block, also while the rotary axes turn between the cycles. Parts attached to each other and parts that can\'t move against each other aren\'t checked against each other. "Collisions" counts them per cycle, its tooltip lists them and a click goes to the next one. **Red marks on the time** show when, the text after the running cycle says what collides, and the 3D view draws the tool and the parts red.\n- **A cycle needs a tool with cutting data** for the material of the Stock, else its moves can\'t be calculated. "Not simulated" counts those cycles, its tooltip says why.\n- The time comes from the feeds at 100 % and the velocities and accelerations of the axes in the machine data. Tool changes and turning the rotary axes aren\'t in it, **the machine takes longer by them**. Custom G-code isn\'t simulated.\n':
        '\n## 2D-Ansichten\nDie Draufsicht (XY) und die Seitenansicht (XZ) zeigen die Zyklen über dem grauen Rohteil, den ausgewählten kräftiger.\n\n- **Mausrad**: zoomt auf den Mauszeiger. **Ziehen**: verschiebt die Ansicht.\n- **Klicke** auf einen Zyklus, um ihn auszuwählen. Der Zyklus unter der Maus wird in den Ansichten und in der Liste orange umrandet.\n- **Alle Zyklen zeigen** angehakt: das ganze Programm. Nicht angehakt: die Zyklen bis zum ausgewählten, um durch das Programm zu gehen.\n\n## Griffe\nDer ausgewählte Zyklus hat Griffe in den 2D-Ansichten.\n- **Eckige Griffe** sind Positionen: zieh einen, um diesen Punkt zu verschieben. **Umschalt** verschiebt den ganzen Zyklus.\n- **Runde Griffe** sind Größen: ein Durchmesser, eine Breite oder das Material neben einer Wand. Sie bewegen sich nur entlang ihrer Richtung.\n- In der Seitenansicht sind die Griffe der Boden (Z) und die Oberseite des Materials. **Umschalt** verschiebt beide.\n- Auch ein Zyklus nach **Achsen drehen** hat Griffe, dort wo sie auf dem Teil liegen. Eine Ansicht zeigt nur einen Griff, der sich in ihrer Ebene bewegt: mit B geneigt verschiebt die XY-Ansicht das Programm-Y eines Punkts und die XZ-Ansicht sein Programm-X, Boden und Oberseite bewegen sich entlang des Werkzeugs.\n- Die Griffe rasten an den Punkten anderer Zyklen, den Ecken des Rohteils, dem Nullpunkt und dem Raster ein. **Alt** schaltet das Einrasten aus, **Esc** bricht das Ziehen ab. Jedes Ziehen ist ein Rückgängig-Schritt.\n\n## 3D-Ansicht\nDer Reiter **3D** zeigt das Teil nach dem ausgewählten Zyklus (oder allen Zyklen), mit den fertigen Formen, nicht den Werkzeugbahnen. Wo der ausgewählte Zyklus **in der Luft** fräsen würde (neben oder über dem Rohteil oder wo ein Zyklus davor schon gefräst hat), wird er durchscheinend gezeigt.\n- **Linke Maustaste** dreht, **mittlere Maustaste** oder **Strg + linke Maustaste** verschiebt, das **Mausrad** zoomt auf den Mauszeiger.\n- **Raster** zeigt oder versteckt das Raster und die Achsen.\n- **XY**, **XZ** und **YZ** in der Ecke der Ansicht schauen gerade auf diese Ebene. Ohne Haken bei **Perspektive** hat alles den gleichen Maßstab, auch was weiter hinten liegt, für exakte Ansichten.\n\n## Simulation\n**Simulieren** zeigt die Bewegungen des ganzen Programms in den 2D- und 3D-Ansichten und spielt sie mit dem Werkzeug ab. Es sind dieselben Bewegungen, die die Maschine bekommt.\n- Unter den Ansichten sind Start, Rückwärts und Pause, der vorherige und der nächste Zyklus, die Zeit und das Tempo (1x ist so schnell wie die Maschine). Ein Klick auf die Zeitleiste oder Ziehen springt dorthin. Die Markierungen in der Farbe der Zyklen zeigen, **wann jeder Zyklus beginnt**: der Tooltip des Strichs darunter nennt den Zyklus, ein Klick darauf springt dorthin.\n- Die Farben zeigen Bewegungen beim **Fräsen**, beim **Eintauchen** und im **Eilgang**. Nur die schon ausgeführten Bewegungen sind zu sehen, nicht die kommenden. Der laufende Zyklus ist in der Liste grün, und **die 3D-Ansicht trägt das Material ab, während sich das Werkzeug bewegt**: Reste in Ecken oder Schnitte neben der Form eines Zyklus sind dort zu sehen.\n- **Pfad** blendet die Linien der Bewegungen ein oder aus, ohne sie ist die gefräste Oberfläche besser zu sehen.\n- Auch die Zyklen nach **Achsen drehen** werden abgetragen, aus bis zu 8 Richtungen. Das Teil steht still und das Werkzeug neigt sich. Ein **Rundmuster mit mehr als 4 Kopien** in verschiedenen Werkzeugrichtungen (z. B. mit B geneigt) wird nicht entlang seiner Bewegungen abgetragen: **jede Kopie zeigt ihre fertige Form**, sobald sie beginnt, und ihre Bewegungen werden nicht auf Kollisionen mit dem Material geprüft.\n- Mit einem **Maschinenmodell** (Einstellungen > Maschinenmodell bearbeiten) zeigt die 3D-Ansicht auch die Maschine: Sie steht still, und das Werkstück bewegt sich mit ihrem Tisch. Die Zeile darunter zeigt die Positionen ihrer Achsen, **rot außerhalb ihres Verfahrwegs**, und „Passt nicht auf die Maschine“ zählt die Zyklen, die darüber hinausgehen. **Nullpunkt X, Y und Z des Rohteils** platzieren das Teil auf der Maschine: wo der Werkstücknullpunkt liegt, gemessen vom Werkstückpunkt des Modells auf dem Tisch. Mit dem Nullpunkt oben auf dem Rohteil ist Nullpunkt Z die Dicke des Rohteils. Mit **Mitte auf Tisch** steht das Rohteil mit seiner Mitte auf dem Werkstückpunkt. **Der Nullpunkt gilt nur für die Simulation, die echte Maschine verwendet ihren eigenen**. **Maschine** zeigt oder versteckt sie, ein Teil, das die Sicht verdeckt, lässt sich im Editor ausblenden (Sichtbar).\n- **Kollisionen** werden nach jeder Änderung im Hintergrund geprüft: Eilgänge ins Material, der Schaft des Werkzeugs, wo ein Schnitt tiefer als die Schneidenlänge ist (bei einem Schaft, der dicker als der Fräser ist), und mit einem Maschinenmodell seine Teile untereinander, gegen das Werkzeug und gegen den Rohteilblock, auch während die Drehachsen zwischen den Zyklen drehen. Teile, die aneinander befestigt sind, und Teile, die sich nicht gegeneinander bewegen können, werden nicht gegeneinander geprüft. "Kollisionen" zählt sie pro Zyklus, der Tooltip listet sie auf und ein Klick geht zur nächsten. **Rote Marken auf der Zeit** zeigen wann, der Text nach dem laufenden Zyklus sagt, was kollidiert, und die 3D-Ansicht zeichnet das Werkzeug und die Teile rot.\n- **Ein Zyklus braucht ein Werkzeug mit Schnittdaten** für das Material des Rohteils, sonst können seine Bewegungen nicht berechnet werden. "Nicht simuliert" zählt diese Zyklen, der Tooltip nennt den Grund.\n- Die Zeit kommt aus den Vorschüben bei 100 % und den Geschwindigkeiten und Beschleunigungen der Achsen in den Maschinendaten. Werkzeugwechsel und das Drehen der Drehachsen sind nicht enthalten, **um sie braucht die Maschine länger**. Eigener G-Code wird nicht simuliert.\n',
    '\n**Settings > Edit Machine Model** holds the data of the machine and puts a 3D model of it together from STL files. The simulation shows it, see below.\n\n## Machine Data\nThe first entry of the list. The programs use it also without a 3D model.\n- **Min. and Max. Spindle Speed**: the RPM of a tool come from its cutting speed and stay in this range, its feeds follow the RPM. The Klipper macros Set_Spindle_RPM and Tool have limits of their own (3500 and 25000), **change them too**: below its minimum Set_Spindle_RPM turns the spindle off.\n- **Max. Velocity X, Y and Z** in mm/min: moves in the job for Klipper and in the simulation are slowed down so that no axis has to be faster. Travel moves run at 15000 mm/min at most. Klipper has these values in mm/s in printer.cfg (max_velocity, max_z_velocity), times 60.\n- **Acceleration X, Y and Z** in mm/s² (max_accel and max_z_accel of Klipper): only for the time of the simulation, the controller of the machine accelerates by itself. Corners are calculated like Klipper does, with its default corner speed of 5 mm/s.\n\n## 3D Model\n\n- Export **one STL file per part that moves as one piece** (frame, carriages, head, table), in mm, Z up, all from the same zero and with every axis at 0. Then they fit together without placing them.\n- **Add STL** copies the files into the folder Machine of the app. **Modify** (or a right-click on a part) replaces the file of a part or deletes the part.\n- **Attached to** is the part that carries it: the part goes along with every movement of that one.\n- **Moved by** is the axis that moves it against that part, **Direction** where it goes when the axis value gets larger. **A table moves the opposite way of its axis**, choose the minus direction there.\n- A, B and C turn the part around a line through the **Pivot**. For an axis that only stops at fixed angles, e.g. every 5 degrees, enter them as its **Increment**: Rotate Axes, the Rotary Pattern and the sides of STEP parts then only accept those angles. 0 is any angle.\n- **Position** and **Rotation** place a file that was exported from another zero. Position, Pivot and the points of Carries are measured from the zero of the part it is attached to, so moving a part takes the parts attached to it along.\n- **Carries** says which part holds the **tool** and which one the **workpiece** is on, each with a point: the spindle nose (where the length of a tool is 0) and the point on the table under the middle of the stock. **The simulation needs both.**\n- **Configuration** saves the whole model with its STL files in one .zip file, as a backup or for another computer, and imports such a file. **The import replaces the current model**, it asks to save it first.\n- **The sliders** below the view move the axes to check the model. Click a part in the view to select it, its arrow shows the movement. The buttons in the corner look straight at a plane and turn the perspective off, like in the other 3D views.\n':
        '\n**Einstellungen > Maschinenmodell bearbeiten** enthält die Daten der Maschine und setzt ein 3D-Modell von ihr aus STL-Dateien zusammen. Die Simulation zeigt es, siehe unten.\n\n## Maschinendaten\nDer erste Eintrag der Liste. Die Programme verwenden sie auch ohne 3D-Modell.\n- **Min. und max. Spindeldrehzahl**: Die Drehzahl eines Werkzeugs kommt aus seiner Schnittgeschwindigkeit und bleibt in diesem Bereich, seine Vorschübe folgen der Drehzahl. Die Klipper-Makros Set_Spindle_RPM und Tool haben eigene Grenzen (3500 und 25000), **ändere sie auch**: unter seinem Minimum schaltet Set_Spindle_RPM die Spindel aus.\n- **Max. Geschwindigkeit X, Y und Z** in mm/min: Bewegungen im Job für Klipper und in der Simulation werden so verlangsamt, dass keine Achse schneller sein muss. Eilbewegungen laufen mit höchstens 15000 mm/min. In Klipper stehen diese Werte in mm/s in printer.cfg (max_velocity, max_z_velocity), mal 60.\n- **Beschleunigung X, Y und Z** in mm/s² (max_accel und max_z_accel von Klipper): nur für die Zeit der Simulation, die Steuerung der Maschine beschleunigt selbst. Ecken werden wie in Klipper berechnet, mit dessen Standardwert von 5 mm/s.\n\n## 3D-Modell\n\n- Exportiere **eine STL-Datei pro Teil, das sich als Ganzes bewegt** (Gestell, Schlitten, Kopf, Tisch), in mm, Z nach oben, alle vom gleichen Nullpunkt und mit jeder Achse auf 0. Dann passen sie ohne Platzieren zusammen.\n- **STL hinzufügen** kopiert die Dateien in den Ordner Machine der App. **Ändern** (oder ein Rechtsklick auf ein Teil) ersetzt die Datei eines Teils oder löscht das Teil.\n- **Befestigt an** ist das Teil, das es trägt: Das Teil macht jede Bewegung von diesem mit.\n- **Bewegt durch** ist die Achse, die es gegenüber diesem Teil bewegt, **Richtung** wohin es geht, wenn der Achswert größer wird. **Ein Tisch bewegt sich entgegen seiner Achse**, wähle dort die Minus-Richtung.\n- A, B und C drehen das Teil um eine Linie durch den **Drehpunkt**. Für eine Achse, die nur bei festen Winkeln anhält, z. B. alle 5 Grad, gib diese als **Schrittweite** ein: Achsen drehen, das Drehmuster und die Seiten von STEP-Teilen nehmen dann nur diese Winkel an. 0 ist jeder Winkel.\n- **Position** und **Drehung** platzieren eine Datei, die von einem anderen Nullpunkt exportiert wurde. Position, Drehpunkt und die Punkte von Trägt werden vom Nullpunkt des Teils gemessen, an dem es befestigt ist, so nimmt ein verschobenes Teil die daran befestigten Teile mit.\n- **Trägt** sagt, welches Teil das **Werkzeug** hält und auf welchem das **Werkstück** liegt, jeweils mit einem Punkt: der Spindelnase (wo die Länge eines Werkzeugs 0 ist) und dem Punkt auf dem Tisch unter der Mitte des Rohteils. **Die Simulation braucht beide.**\n- **Konfiguration** speichert das ganze Modell mit seinen STL-Dateien in einer .zip-Datei, als Sicherung oder für einen anderen Computer, und importiert eine solche Datei. **Der Import ersetzt das aktuelle Modell**, er bietet vorher an, es zu speichern.\n- **Die Regler** unter der Ansicht bewegen die Achsen, um das Modell zu prüfen. Ein Klick auf ein Teil in der Ansicht wählt es aus, sein Pfeil zeigt die Bewegung. Die Knöpfe in der Ecke schauen gerade auf eine Ebene und schalten die Perspektive aus, wie in den anderen 3D-Ansichten.\n',
    "**Acceleration** of the axis in mm/s² (Klipper: max_accel and max_z_accel in printer.cfg). **Only for the time of the simulation**, the job doesn't change: the controller of the machine accelerates by itself.":
        '**Beschleunigung** der Achse in mm/s² (Klipper: max_accel und max_z_accel in printer.cfg). **Nur für die Zeit der Simulation**, der Job ändert sich nicht: Die Steuerung der Maschine beschleunigt selbst.',
    'Acceleration {axis}':
        'Beschleunigung {axis}',
    'Import Geometry':
        'Geometrie importieren',
    "Shows a DXF drawing or the contours of a STEP part and mills nothing. **Drag one of its lines to move it.** **Click a contour in the view** (Ctrl + click adds more) and choose above the view what to mill there: the new cycle gets **a copy of the contour** that you can change, moving the drawing later doesn't move it. **After Rotate Axes the drawing lies in the tilted plane.**":
        'Zeigt eine DXF-Zeichnung oder die Konturen eines STEP-Teils und fräst nichts. **Ziehe an einer ihrer Linien, um sie zu verschieben.** **Klicke in der Ansicht auf eine Kontur** (Strg + Klick fügt weitere hinzu) und wähle über der Ansicht, was dort gefräst wird: Der neue Zyklus bekommt **eine Kopie der Kontur**, die du ändern kannst, ein späteres Verschieben der Zeichnung bewegt ihn nicht. **Nach Achsen drehen liegt die Zeichnung in der geneigten Ebene.**',
    'X Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.':
        'X-Position: wo der Bezugspunkt der Zeichnung liegt. Die Zeichnung in der Ansicht zu ziehen verschiebt ihn auch.',
    'Y Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.':
        'Y-Position: wo der Bezugspunkt der Zeichnung liegt. Die Zeichnung in der Ansicht zu ziehen verschiebt ihn auch.',
    'Z Position: height of the plane the drawing lies in. **New cycles start there**: it is the top of their material, so usually the surface to mill. **For a STEP part it is the top of the part**, its contours lie below it and new cycles get their depth from them.':
        'Z-Position: Höhe der Ebene, in der die Zeichnung liegt. **Neue Zyklen beginnen dort**: Sie ist die Oberkante ihres Materials, also meist die zu fräsende Fläche. **Bei einem STEP-Teil ist es die Oberseite des Teils**, seine Konturen liegen darunter und neue Zyklen bekommen ihre Tiefe von ihnen.',
    'Reference Point: the point of the drawing that lies at X and Y, and that it turns and scales around.':
        'Bezugspunkt: der Punkt der Zeichnung, der auf X und Y liegt und um den sie gedreht und skaliert wird.',
    'Rotation Angle: turns the drawing counterclockwise around its Reference Point, in degrees.':
        'Drehwinkel: dreht die Zeichnung gegen den Uhrzeigersinn um ihren Bezugspunkt, in Grad.',
    'Reference Point':
        'Bezugspunkt',
    'Ticked: the elements of this layer are shown and can be selected.':
        'Angehakt: Die Elemente dieser Ebene werden gezeigt und können ausgewählt werden.',
    'Its Zero':
        'Ihr Nullpunkt',
    'Lower Left':
        'Unten links',
    'The drawing is far from its zero, so its lower left corner is the Reference Point.':
        'Die Zeichnung liegt weit von ihrem Nullpunkt entfernt, deshalb ist ihre linke untere Ecke der Bezugspunkt.',
    'The program file holds no drawing for it. Load the file again with "Replace File".':
        'Die Programmdatei enthält keine Zeichnung dafür. Lade die Datei mit "Datei ersetzen" neu.',
    'Layer {name}':
        'Ebene {name}',
    'Scale ({value}) must be above 0.':
        'Maßstab ({value}) muss über 0 liegen.',
    'Pocket':
        'Tasche',
    'Profile Inside':
        'Innen',
    'Mill Profile along the inside of each contour, one tool diameter wide':
        'Kontur fräsen entlang der Innenseite jeder Kontur, einen Werkzeugdurchmesser breit',
    'Profile Outside':
        'Außen',
    'Mill Profile around each contour, one tool diameter wide':
        'Kontur fräsen außen um jede Kontur, einen Werkzeugdurchmesser breit',
    'Drill':
        'Bohren',
    'Drills a hole in the center of each circle, with the diameter of the tool. Several holes of the same depth become one Drill Points cycle':
        'Bohrt in der Mitte jedes Kreises, mit dem Durchmesser des Werkzeugs. Mehrere Bohrungen derselben Tiefe werden ein Zyklus Punkte bohren',
    'Equal Holes':
        'Gleiche Bohrungen',
    'Also chooses all other circles with the size of the chosen ones. Ctrl + click removes one again':
        'Wählt auch alle anderen Kreise mit der Größe der gewählten. Strg + Klick entfernt wieder einen',
    '**Click the circles of the drawing in the view to drill**, a click on one that is already a hole removes it. Escape or "From Geometry" ends it.':
        '**Klicke in der Ansicht auf die Kreise der Zeichnung, die gebohrt werden sollen**, ein Klick auf einen, der schon eine Bohrung ist, entfernt sie. Escape oder "Aus Geometrie" beendet es.',
    'Drill Points':
        'Punkte bohren',
    'Drills **many holes of the same depth** with one cycle, each one pecked in passes of Step Z like Drill Hole. With "From Geometry" the holes come from the circles of a drawing.':
        'Bohrt **viele Löcher derselben Tiefe** mit einem Zyklus, jedes in Schritten von Zustellung Z mit Rückzug wie beim Zyklus Bohrung. Mit "Aus Geometrie" kommen die Bohrungen aus den Kreisen einer Zeichnung.',
    'Holes: the center of one hole per line, e.g. X10 Y20. A missing X or Y keeps the value of the line before. **"From Geometry" adds the center of each circle you click in the view**, a click on one that is already there removes it. In the view Shift + drag moves all holes.':
        'Bohrungen: die Mitte einer Bohrung pro Zeile, z. B. X10 Y20. Fehlt X oder Y, gilt der Wert der Zeile davor. **"Aus Geometrie" fügt die Mitte jedes Kreises hinzu, auf den du in der Ansicht klickst**, ein Klick auf eine vorhandene Bohrung entfernt sie. In der Ansicht verschiebt Umschalt + Ziehen alle Bohrungen.',
    'Shortest Way: the tool begins at the first hole of the list and takes **the others in the order with a short way**. Off: in the order of the list.':
        'Kürzester Weg: Das Werkzeug beginnt bei der ersten Bohrung der Liste und nimmt **die anderen in der Reihenfolge mit einem kurzen Weg**. Aus: in der Reihenfolge der Liste.',
    'There are no holes yet, write one per line, e.g. X10 Y20.':
        'Es gibt noch keine Bohrungen, schreibe eine pro Zeile, z. B. X10 Y20.',
    'Holes':
        'Bohrungen',
    'Shortest Way':
        'Kürzester Weg',
    "This contour isn't a circle, a hole needs one.":
        'Diese Kontur ist kein Kreis, eine Bohrung braucht einen.',
    'Holes line {line}: the first hole needs X and Y, e.g. X10 Y20.':
        'Bohrungen Zeile {line}: Die erste Bohrung braucht X und Y, z. B. X10 Y20.',
    'Holes line {line}: "{word}" is not X or Y with a number, e.g. X10 Y20.':
        'Bohrungen Zeile {line}: "{word}" ist nicht X oder Y mit einer Zahl, z. B. X10 Y20.',
    '{count} holes':
        '{count} Bohrungen',
    'Profile Left':
        'Links',
    'Mill Profile, the material on the left of each open contour along its arrows':
        'Kontur fräsen, das Material links von jeder offenen Kontur entlang ihrer Pfeile',
    'Profile Right':
        'Rechts',
    'Mill Profile, the material on the right of each open contour along its arrows':
        'Kontur fräsen, das Material rechts von jeder offenen Kontur entlang ihrer Pfeile',
    'Replace File':
        'Datei ersetzen',
    "Loads a changed or another file into this drawing, which keeps its place. The cycles made from it don't change":
        'Lädt eine geänderte oder andere Datei in diese Zeichnung, die ihren Platz behält. Die daraus gemachten Zyklen ändern sich nicht',
    'Click a contour or a surface of a part in the view. Ctrl + click adds more, Shift + click takes a single line.':
        'Klicke in der Ansicht auf eine Kontur oder eine Fläche eines Teils. Strg + Klick fügt weitere hinzu, Umschalt + Klick nimmt eine einzelne Linie.',
    'Mill the chosen contours ({closed} closed, {open} open):':
        'Die gewählten Konturen fräsen ({closed} geschlossen, {open} offen):',
    'Plane View':
        'Ebenenansicht',
    'Ticked: the 2D views show the part in the tilted plane of the selected cycle, XY looks along the tool. Not ticked: along the axes of the part':
        'Angehakt: Die 2D-Ansichten zeigen das Teil in der geneigten Ebene des ausgewählten Zyklus, XY blickt entlang des Werkzeugs. Ohne Haken: entlang der Achsen des Teils',
    'Path: one move per line. The first line is the start point (G1 X0 Y0), then G1 X Y for a line, G2 (clockwise) or G3 (counterclockwise) X Y I J for an arc with its center at I J relative to the start of the arc. A missing X or Y keeps the last value. Text after ; is ignored. **If the path ends at its start it is closed and milled all around.** **"From Geometry" copies a contour of a drawing**: press it, then click the contour in the view. **"Reverse" mills the same material in the other direction.**':
        'Pfad: eine Bewegung pro Zeile. Die erste Zeile ist der Startpunkt (G1 X0 Y0), dann G1 X Y für eine Gerade, G2 (im Uhrzeigersinn) oder G3 (gegen den Uhrzeigersinn) X Y I J für einen Bogen mit dem Mittelpunkt bei I J relativ zum Bogenanfang. Ein fehlendes X oder Y behält den letzten Wert. Text nach ; wird ignoriert. **Endet der Pfad an seinem Start, ist er geschlossen und wird rundum gefräst.** **"Aus Geometrie" kopiert eine Kontur einer Zeichnung**: Drücke es, dann klicke in der Ansicht auf die Kontur. **"Umkehren" fräst dasselbe Material in der anderen Richtung.**',
    '**Click a contour of the drawing in the view**, its copy replaces the path. Ctrl + click adds connected contours, Ctrl + Shift + click a single element. Escape or "From Geometry" ends it.':
        '**Klicke in der Ansicht auf eine Kontur der Zeichnung**, ihre Kopie ersetzt den Pfad. Strg + Klick fügt verbundene Konturen hinzu, Strg + Umschalt + Klick ein einzelnes Element. Escape oder "Aus Geometrie" beendet es.',
    "The chosen contours aren't connected, the path has to be a single line.":
        'Die gewählten Konturen sind nicht verbunden, der Pfad muss eine einzelne Linie sein.',
    'Reverse':
        'Umkehren',
    'The tool mills the same material in the other direction: turns the path around and switches Material on the Right':
        'Das Werkzeug fräst dasselbe Material in der anderen Richtung: dreht den Pfad um und schaltet Material rechts um',
    'The machine model has no {axis} axis.':
        'Das Maschinenmodell hat keine {axis}-Achse.',
    "{axis} can't turn to {angle}°, its travel in the machine model is {low}° to {high}°.":
        '{axis} kann nicht auf {angle}° drehen, der Verfahrweg im Maschinenmodell ist {low}° bis {high}°.',
    "{axis} can't stop at {angle}°, only every {increment}° (machine model). Nearest: {near}.":
        '{axis} kann nicht bei {angle}° anhalten, nur alle {increment}° (Maschinenmodell). Am nächsten: {near}.',
    'Copy {number}: {problem}':
        'Kopie {number}: {problem}',
    "The machine can't turn this side to the tool: {axis} would have to stop at {angle}°, but it only stops every {increment}° (machine model).":
        'Die Maschine kann diese Seite nicht zum Werkzeug drehen: {axis} müsste bei {angle}° anhalten, hält aber nur alle {increment}° (Maschinenmodell).',
    '**Increment**: for a modulo axis, which only stops at fixed angles (e.g. a head that locks in teeth): the degrees between them, counted from 0. 5 allows 0, 5, 10 and so on. **0: it stops at any angle.** Rotate Axes and the Rotary Pattern show an error for other angles, and a side of a STEP part is only turned to angles the axis can stop at. It belongs to the axis, like the travel.':
        '**Schrittweite**: für eine Modulo-Achse, die nur bei festen Winkeln anhält (z. B. ein Kopf, der in Zähnen einrastet): die Grad dazwischen, ab 0 gezählt. 5 erlaubt 0, 5, 10 und so weiter. **0: Sie hält bei jedem Winkel an.** Achsen drehen und das Drehmuster zeigen bei anderen Winkeln einen Fehler, und eine Seite eines STEP-Teils wird nur auf Winkel gedreht, bei denen die Achse anhalten kann. Sie gehört zur Achse, wie der Verfahrweg.',
    '{axis} Increment':
        '{axis} Schrittweite',
    '{axis} only stops every {increment}° (machine model): it turns by whole increments, at least one':
        '{axis} hält nur alle {increment}° an (Maschinenmodell): dreht um ganze Schritte, mindestens einen',
    'From Geometry':
        'Aus Geometrie',
    "The path of the pocket isn't closed: it has to end at its start.":
        'Der Pfad der Tasche ist nicht geschlossen: Er muss an seinem Start enden.',
    'The pocket needs too many side steps. Use a larger tool or one with a larger cutting cross-section.':
        'Die Tasche braucht zu viele seitliche Zustellungen. Nimm ein größeres Werkzeug oder eines mit größerem Schnittquerschnitt.',
    "A gap in the pocket is only just wide enough for the tool, the roughing with the Finishing Allowance doesn't fit into it. Reduce the Finishing Allowance or use a smaller tool.":
        'Eine Lücke in der Tasche ist nur gerade breit genug für das Werkzeug, das Schruppen mit dem Schlichtaufmaß passt nicht hinein. Verringere das Schlichtaufmaß oder nimm ein kleineres Werkzeug.',
    "The tool (diameter {diameter}) doesn't fit anywhere into the pocket.":
        'Das Werkzeug (Durchmesser {diameter}) passt nirgends in die Tasche.',
    "Island {number} isn't closed: it has to end at its start.":
        'Insel {number} ist nicht geschlossen: Sie muss an ihrem Start enden.',
    'Island {number}: {error}':
        'Insel {number}: {error}',
    'Contour Pocket':
        'Konturtasche',
    'Islands':
        'Inseln',
    'Clears everything inside a closed path, **except the islands in it**. It is cut in rings from the middle to the walls, entered on a ramp, then all walls get their finishing passes. **Where the tool does not fit (a gap narrower than the tool), the material stays**, the views show it. With "From Geometry" the path and the islands come from a drawing.':
        'Räumt alles innerhalb eines geschlossenen Pfads aus, **außer den Inseln darin**. Es wird in Ringen von der Mitte zu den Wänden gefräst, über eine Rampe angefahren, danach werden alle Wände geschlichtet. **Wo das Werkzeug nicht hineinpasst (eine Lücke schmaler als das Werkzeug), bleibt das Material stehen**, die Ansichten zeigen es. Mit "Aus Geometrie" kommen der Pfad und die Inseln aus einer Zeichnung.',
    'Path: the outer wall of the pocket, one move per line. The first line is the start point (G1 X0 Y0), then G1 X Y for a line, G2 (clockwise) or G3 (counterclockwise) X Y I J for an arc with its center at I J relative to the start of the arc. **It has to end at its start.** Its direction doesn\'t matter. **"From Geometry" copies a contour of a drawing**: press it, then click the contour in the view.':
        'Pfad: die äußere Wand der Tasche, eine Bewegung pro Zeile. Die erste Zeile ist der Startpunkt (G1 X0 Y0), dann G1 X Y für eine Gerade, G2 (im Uhrzeigersinn) oder G3 (gegen den Uhrzeigersinn) X Y I J für einen Bogen mit dem Mittelpunkt bei I J relativ zum Bogenanfang. **Er muss an seinem Start enden.** Seine Richtung spielt keine Rolle. **"Aus Geometrie" kopiert eine Kontur einer Zeichnung**: Drücke es, dann klicke in der Ansicht auf die Kontur.',
    'Islands: what stays standing in the pocket, up to the top of the material. Closed paths like Path, **each one begins with a G0 line** (its start point). Empty: no islands. **"From Geometry" adds the contours you click in the view**, a click on one that is already an island removes it. In the view Shift + drag on a corner moves the whole island.':
        'Inseln: was in der Tasche stehen bleibt, bis zur Oberkante des Materials. Geschlossene Pfade wie Pfad, **jede beginnt mit einer G0-Zeile** (ihrem Startpunkt). Leer: keine Inseln. **"Aus Geometrie" fügt die Konturen hinzu, auf die du in der Ansicht klickst**, ein Klick auf eine, die schon eine Insel ist, entfernt sie. In der Ansicht verschiebt Umschalt + Ziehen an einer Ecke die ganze Insel.',
    "the tool doesn't fit everywhere in the pocket, material stays standing there (places: {count}).":
        'das Werkzeug passt nicht überall in die Tasche, dort bleibt Material stehen (Stellen: {count}).',
    '**Click the closed contours of the drawing in the view that stay standing**, a click on an island removes it. Ctrl + Shift + click puts one together from single elements. Escape or "From Geometry" ends it.':
        '**Klicke in der Ansicht auf die geschlossenen Konturen der Zeichnung, die stehen bleiben**, ein Klick auf eine Insel entfernt sie. Strg + Umschalt + Klick setzt eine aus einzelnen Elementen zusammen. Escape oder "Aus Geometrie" beendet es.',
    "This contour isn't closed, a pocket and its islands need closed ones.":
        'Diese Kontur ist nicht geschlossen, eine Tasche und ihre Inseln brauchen geschlossene.',
    "{count} open lines inside the pocket aren't islands, it mills over them. Only closed contours stay standing.":
        '{count} offene Linien in der Tasche sind keine Inseln, sie fräst darüber. Nur geschlossene Konturen bleiben stehen.',
    'Copies contours of an imported drawing or part: press it, then click them in the view. Without a drawing in this plane it loads one':
        'Kopiert Konturen einer importierten Zeichnung oder eines Teils: Drücke es, dann klicke sie in der Ansicht an. Ohne eine Zeichnung in dieser Ebene lädt es eine',
    'Clears the inside of each contour, the closed contours in it stay standing as islands. To keep only some of them, choose those too (Ctrl + click). Contour Pocket, or Circular Pocket for a circle without islands':
        'Räumt das Innere jeder Kontur aus, die geschlossenen Konturen darin bleiben als Inseln stehen. Um nur einige davon zu behalten, wähle diese auch aus (Strg + Klick). Konturtasche, oder Kreistasche für einen Kreis ohne Inseln',
    "\n**Add Other > Import Geometry** puts a DXF drawing or the contours of a STEP part into the program, below the selected cycle like a tool change. It mills nothing: it shows where the contours lie, and makes cycles from them.\n\n- **Place it** with X, Y, Z, Rotation Angle and Scale or drag one of its lines while it is selected. Its Reference Point (the white square) snaps to the stock and to other cycles, hold Alt to move it freely. The points of other cycles snap to the corners and centers of the drawing. **Z is the surface to mill**: new cycles begin there.\n- **Click a contour** in the view, **Ctrl + click** adds more. The red arrows show its direction, a closed contour starts where you clicked it.\n- **Single lines**: tick **Single Lines** above the view (or hold Shift), then a click takes only that line or arc, and Ctrl + click adds more. **Profile Left** or **Profile Right** mills along them with an open Mill Profile, the material on that side of the arrows. Connected lines become one path, others one cycle each. Along a STEP part the path ends before the next wall, and a side where the tool would cut into the part is refused. **The tool goes down beside the line**: in a pocket mill the inside first.\n- **Choose above the view what to mill**: Pocket, Face, Profile Inside or Outside, Drill for circles, Profile Left or Right for open contours. The new cycles use the last tool below the drawing, set their depth next.\n- **Many holes**: choose one circle and press **Equal Holes** above the view, then all circles of its size are chosen, in a STEP part only real holes. **Drill** makes one **Drill Points** cycle of all holes with the same depth. It lists their centers and the tool takes a short way between them.\n- **Pocket** leaves the closed contours inside the chosen one standing as **islands**. To mill over some of them, choose the outer contour and with Ctrl + click only the ones that stay. To mill over all of them, empty Islands of the new cycle.\n- **An existing Mill Profile, Contour Pocket or Drill Points** takes contours too: press **From Geometry** beside its Path, Islands or Holes, then click the contour. For Islands and Holes every click adds one or removes it.\n- **The other direction**: press **Reverse** beside the Path of a Mill Profile. The same side is milled, the tool runs the other way, e.g. for conventional instead of climb milling.\n- **The cycles hold a copy of the contour**: change them like any other cycle. Moving, replacing or deleting the drawing doesn't change them.\n- **After Rotate Axes the drawing lies in the tilted plane.** Plane View (above the views) then shows that plane straight from above, untick it to see the part along its own axes.\n- The drawing is saved in the program, the file isn't needed any more. **Replace File** loads a changed one in its place.\n- Drawings to try are in the folder **Examples/DXF** of the app.\n\n## A finished part (STEP)\nImport Geometry also reads the **finished part** from a STEP file. Its contours are those seen **from above**. **Rotation around X, Y and Z** turn it (in this order, in degrees), then its contours are found again for the side that is up: 180 around X turns it upside down.\n\n- **The 3D view shows the finished part** translucent while the import is selected, also inside the stock. Tick **Part** above the view to keep it visible for all cycles and in the simulation. Its edges only show while the import is selected, otherwise milled surfaces cover the part behind them, so you see how deep they really are.\n- **A cycle that cuts into the finished part** gets an orange background in the list, its tooltip and the top bar say where. The app checks the moves of the tool, also beside and beyond the milled area, a moment after each change. Less than about 0.1 mm isn't reported (a little more for large parts). A cycle is checked against the next import above it, and against others that don't lie in the same place. It is only a warning, the program can still run. Turning the import off turns the check off.\n- **To turn the part over by hand**, add a **Stock (new Operation)** with Add Other, copy the import below it and turn it with Rotation around X or Y. **Size from Part** on that Stock fits it. Cycles you already made don't turn with the part.\n- **Z is the top of the part.** Its contours lie at their heights below it, each height is a layer that can be turned off.\n- Shown are the edges around flat floors and along the foot of vertical walls. What the tool can't reach from above is left out.\n- **New cycles get Z and Stock in Z from the part**: from the top of the part down to the floor of the contour. Where another cycle has already removed the material above, make Stock in Z smaller to save time.\n- Where several edges lie on each other a click takes the **lowest** one. Turn off its layer to take the one above.\n- **Pocket** keeps what stands on its floor as islands and mills over holes in it.\n- **In the 3D view** click an edge, a surface or a wall: the wall of a pocket or a hole stands for its contour.\n- **The sides of the part**: with the import selected, turn the 3D view and click a hole, a pocket or a face on a side, then choose what to mill. The program gets a **Rotate Axes** to that side, the cycle and a **Reset Rotation** after it. More cycles for the same side go below the same Rotate Axes. The app uses the rotary axes of the **machine model** and their travel and increments (Settings > Edit Machine Model), e.g. A and C or B and C, and says when they can't turn a side to the tool. Without a model it assumes A, B and C. With no A and no B axis an outer wall stands for the contour at its foot. **Run the simulation before milling**, it also checks collisions if the machine has a model.\n- **A surface that runs on under other material**, e.g. the floor of a dovetail or T-slot groove, is chosen with its real edges. **Pocket** and **Face** mill the part of it a normal cutter reaches from above. Then add a Tool Change to a slitting, T-slot or dovetail cutter below, choose the surface again and press **Undercut**: it mills the covered edges from the open end of the groove, as close as the cutter and its neck get without touching the part. On the Cutters page enter its neck as the **Shank Diameter**, the height of its edges as the **Cutter Length** and the **Flank Angle** (90, or e.g. 60 for a dovetail cutter). **The cutter goes down beside the part, so there must be room at both ends.** In a groove higher than the cutter it mills only the lowest level: duplicate the cycle with a higher Z for the next one.\n- **Click inside a surface** to choose it, and **Face** above the view to mill it flat down to its height. If nothing is in the way it is a Face Surface, else a Contour Pocket that goes over the open sides and stops at the walls. It is made for the last tool below the import: make it again for a bigger tool.\n- **To face the top**, set Z lower than the top of the stock, by what should come off. With the size of the stock defined, Face starts at its top.\n- **A floor with an open side**: Pocket stops at that edge and leaves material in its corners, **Face** goes past it.\n- **Not read**: chamfers, slopes and curved surfaces. At a rounded floor edge the wall ends where the rounding begins, so check the depth.\n\n## The path of a Mill Profile\nA Mill Profile made from a drawing holds its path as text, which you can change or copy.\n\n- **The start** of a closed contour is the element you clicked. To move it, press **From Geometry** beside Path and click where it should start.\n- **The direction**: press **Reverse** beside Path, see above.\n- **Files**: STEP parts and ASCII DXF with lines, arcs, circles, polylines, ellipses, splines and blocks, converted to mm.\n":
        '\n**Weiteres hinzufügen > Geometrie importieren** fügt eine DXF-Zeichnung oder die Konturen eines STEP-Teils in das Programm ein, unter dem ausgewählten Zyklus wie ein Werkzeugwechsel. Sie fräst nichts: Sie zeigt, wo die Konturen liegen, und macht Zyklen daraus.\n\n- **Platziere sie** mit X, Y, Z, Drehwinkel und Maßstab oder ziehe an einer ihrer Linien, während sie ausgewählt ist. Ihr Bezugspunkt (das weiße Quadrat) rastet am Rohteil und an anderen Zyklen ein, mit Alt bewegst du sie frei. Die Punkte anderer Zyklen rasten an den Ecken und Mittelpunkten der Zeichnung ein. **Z ist die zu fräsende Fläche**: Neue Zyklen beginnen dort.\n- **Klicke in der Ansicht auf eine Kontur**, **Strg + Klick** fügt weitere hinzu. Die roten Pfeile zeigen ihre Richtung, eine geschlossene Kontur beginnt dort, wo du sie angeklickt hast.\n- **Einzelne Linien**: Setze über der Ansicht den Haken bei **Einzelne Linien** (oder halte Umschalt), dann nimmt ein Klick nur diese Linie oder diesen Bogen, und Strg + Klick fügt weitere hinzu. **Links** oder **Rechts** fräst mit einem offenen Kontur fräsen an ihnen entlang, das Material auf dieser Seite der Pfeile. Verbundene Linien werden ein Pfad, andere je ein Zyklus. An einem STEP-Teil endet der Pfad vor der nächsten Wand, und eine Seite, auf der das Werkzeug in das Teil schneiden würde, wird abgelehnt. **Das Werkzeug fährt neben der Linie nach unten**: Fräse in einer Tasche zuerst das Innere.\n- **Wähle über der Ansicht, was gefräst wird**: Tasche, Planen, Innen oder Außen an der Kontur entlang, Bohren für Kreise, Links oder Rechts für offene Konturen. Die neuen Zyklen verwenden das letzte Werkzeug unter der Zeichnung, stelle danach ihre Tiefe ein.\n- **Viele Bohrungen**: Wähle einen Kreis und drücke **Gleiche Bohrungen** über der Ansicht, dann sind alle Kreise seiner Größe gewählt, in einem STEP-Teil nur echte Löcher. **Bohren** macht aus allen mit derselben Tiefe einen Zyklus **Punkte bohren**. Er listet ihre Mittelpunkte auf und das Werkzeug nimmt einen kurzen Weg zwischen ihnen.\n- **Tasche** lässt die geschlossenen Konturen in der gewählten als **Inseln** stehen. Um einige davon wegzufräsen, wähle die äußere Kontur und mit Strg + Klick nur die, die stehen bleiben. Um alle wegzufräsen, leere Inseln im neuen Zyklus.\n- **Ein vorhandener Zyklus Kontur fräsen, Konturtasche oder Punkte bohren** übernimmt auch Konturen: Drücke **Aus Geometrie** neben Pfad, Inseln oder Bohrungen, dann klicke auf die Kontur. Bei Inseln und Bohrungen fügt jeder Klick eine hinzu oder entfernt sie.\n- **Die andere Richtung**: Drücke **Umkehren** neben dem Pfad eines Zyklus Kontur fräsen. Es wird dieselbe Seite gefräst, das Werkzeug fährt andersherum, z. B. für Gegenlauf- statt Gleichlauffräsen.\n- **Die Zyklen enthalten eine Kopie der Kontur**: Ändere sie wie jeden anderen Zyklus. Die Zeichnung zu verschieben, zu ersetzen oder zu löschen ändert sie nicht.\n- **Nach Achsen drehen liegt die Zeichnung in der geneigten Ebene.** Ebenenansicht (über den Ansichten) zeigt diese Ebene dann gerade von oben, ohne Haken siehst du das Teil entlang seiner eigenen Achsen.\n- Die Zeichnung wird im Programm gespeichert, die Datei wird nicht mehr gebraucht. **Datei ersetzen** lädt eine geänderte an ihre Stelle.\n- Zeichnungen zum Ausprobieren liegen im Ordner **Examples/DXF** der App.\n\n## Ein fertiges Teil (STEP)\nGeometrie importieren liest auch das **fertige Teil** aus einer STEP-Datei. Seine Konturen sind die **von oben** gesehenen. **Drehung um X, Y und Z** drehen es (in dieser Reihenfolge, in Grad), danach werden seine Konturen für die Seite neu gesucht, die oben liegt: 180 um X stellt es auf den Kopf.\n\n- **Die 3D-Ansicht zeigt das fertige Teil** durchscheinend, solange der Import ausgewählt ist, auch im Rohteil. Hake **Teil** über der Ansicht an, damit es bei allen Zyklen und in der Simulation sichtbar bleibt. Seine Kanten sind nur zu sehen, solange der Import ausgewählt ist, sonst verdecken gefräste Flächen das Teil dahinter, damit du siehst, wie tief sie wirklich sind.\n- **Ein Zyklus, der in das fertige Teil schneidet**, bekommt in der Liste einen orangen Hintergrund, sein Tooltip und die obere Leiste sagen wo. Die App prüft die Bewegungen des Werkzeugs, auch neben und hinter der gefrästen Fläche, kurz nach jeder Änderung. Weniger als etwa 0.1 mm wird nicht gemeldet (bei großen Teilen etwas mehr). Ein Zyklus wird mit dem nächsten Import über ihm verglichen, und mit anderen, die nicht an derselben Stelle liegen. Es ist nur eine Warnung, das Programm kann trotzdem laufen. Schaltest du den Import aus, ist auch die Prüfung aus.\n- **Um das Teil von Hand umzudrehen**, füge mit Weiteres hinzufügen ein **Rohteil (neue Aufspannung)** ein, kopiere den Import darunter und drehe ihn mit Drehung um X oder Y. **Größe aus Teil** an diesem Rohteil passt es an. Schon gemachte Zyklen drehen sich nicht mit.\n- **Z ist die Oberseite des Teils.** Seine Konturen liegen auf ihren Höhen darunter, jede Höhe ist eine Ebene, die sich ausschalten lässt.\n- Gezeigt werden die Kanten um ebene Böden und am Fuß senkrechter Wände. Was das Werkzeug von oben nicht erreicht, fehlt.\n- **Neue Zyklen bekommen Z und Material in Z vom Teil**: von der Oberseite des Teils bis zum Boden der Kontur. Wo ein anderer Zyklus das Material darüber schon entfernt hat, spart ein kleineres Material in Z Zeit.\n- Wo mehrere Kanten übereinander liegen, nimmt ein Klick die **unterste**. Schalte ihre Ebene aus, um die darüber zu nehmen.\n- **Tasche** lässt stehen, was auf ihrem Boden steht (Inseln), und fräst über Löcher darin hinweg.\n- **In der 3D-Ansicht** klickst du auf eine Kante, eine Fläche oder eine Wand: Die Wand einer Tasche oder eines Lochs steht für ihre Kontur.\n- **Die Seiten des Teils**: Drehe bei ausgewähltem Import die 3D-Ansicht und klicke auf ein Loch, eine Tasche oder eine Fläche an einer Seite, dann wähle, was gefräst wird. Das Programm bekommt ein **Achsen drehen** zu dieser Seite, den Zyklus und danach ein **Drehung zurücksetzen**. Weitere Zyklen für dieselbe Seite kommen unter dasselbe Achsen drehen. Die App verwendet die Drehachsen des **Maschinenmodells** mit ihrem Verfahrweg und ihrer Schrittweite (Einstellungen > Maschinenmodell bearbeiten), z. B. A und C oder B und C, und meldet, wenn sie eine Seite nicht zum Werkzeug drehen können. Ohne Modell nimmt sie A, B und C an. Ohne A- und B-Achse steht eine Außenwand für die Kontur an ihrem Fuß. **Lass vor dem Fräsen die Simulation laufen**, mit einem Maschinenmodell prüft sie auch Kollisionen.\n- **Eine Fläche, die unter anderem Material weitergeht**, z. B. der Boden einer Schwalbenschwanz- oder T-Nut, wird mit ihren echten Kanten gewählt. **Tasche** und **Planen** fräsen den Teil, den ein normaler Fräser von oben erreicht. Füge danach darunter einen Werkzeugwechsel zu einem Schlitz-, T-Nuten- oder Schwalbenschwanzfräser ein, wähle die Fläche wieder und drücke **Hinterschnitt**: Er fräst die verdeckten Kanten vom offenen Ende der Nut aus, so nah, wie der Fräser und sein Hals kommen, ohne das Teil zu berühren. Gib auf der Seite Fräser seinen Hals als **Schaftdurchmesser**, die Höhe seiner Schneiden als **Schneidenlänge** und den **Flankenwinkel** ein (90, oder z. B. 60 für einen Schwalbenschwanzfräser). **Der Fräser fährt neben dem Teil nach unten, an beiden Enden muss also Platz sein.** In einer Nut, die höher ist als der Fräser, fräst er nur die unterste Ebene: Dupliziere den Zyklus mit einem höheren Z für die nächste.\n- **Klicke in eine Fläche**, um sie zu wählen, und über der Ansicht auf **Planen**, um sie bis auf ihre Höhe eben zu fräsen. Ist nichts im Weg, wird es ein Planfräsen, sonst eine Konturtasche, die über die offenen Seiten hinausgeht und an den Wänden aufhört. Sie gilt für das letzte Werkzeug unter dem Import: Mach sie für ein größeres Werkzeug neu.\n- **Um die Oberseite zu planen**, setze Z tiefer als die Oberseite des Rohteils, um das, was weg soll. Mit definierter Größe des Rohteils beginnt Planen an dessen Oberseite.\n- **Ein Boden mit einer offenen Seite**: Tasche hört an dieser Kante auf und lässt in ihren Ecken Material stehen, **Planen** geht darüber hinaus.\n- **Nicht gelesen** werden Fasen, Schrägen und gewölbte Flächen. An einer gerundeten Bodenkante endet die Wand, wo die Rundung beginnt, prüfe also die Tiefe.\n\n## Der Pfad von Kontur fräsen\nEin Zyklus Kontur fräsen aus einer Zeichnung enthält seinen Pfad als Text, den du ändern oder kopieren kannst.\n\n- **Der Start** einer geschlossenen Kontur ist das Element, auf das du geklickt hast. Um ihn zu verschieben, drücke **Aus Geometrie** neben Pfad und klicke dorthin, wo sie beginnen soll.\n- **Die Richtung**: Drücke **Umkehren** neben Pfad, siehe oben.\n- **Dateien**: STEP-Teile und ASCII-DXF mit Linien, Bögen, Kreisen, Polylinien, Ellipsen, Splines und Blöcken, in mm umgerechnet.\n',
    "The rotary axes of the machine can't turn this side to the tool.":
        'Die Drehachsen der Maschine können diese Seite nicht zum Werkzeug drehen.',
    'From the side, Rotate Axes to {angles}:':
        'Von der Seite, Achsen drehen auf {angles}:',
    'Undercut':
        'Hinterschnitt',
    'Flank Angle':
        'Flankenwinkel',
    'Undercut: mills under other material with a slitting, T-slot or dovetail cutter, **only along an open path**. The whole Stock in Z is cut at once, and the cutter goes down and up beyond both ends of the path: **there must be room beside the part**. **The way for its neck has to be milled before**, and Stock in XY is the width under the material. The cutter needs a Shank Diameter (its neck) smaller than its Diameter.':
        'Hinterschnitt: fräst mit einem Schlitz-, T-Nuten- oder Schwalbenschwanzfräser unter anderem Material, **nur entlang eines offenen Pfads**. Das ganze Material in Z wird auf einmal gefräst, und der Fräser fährt hinter beiden Enden des Pfads nach unten und oben: **Neben dem Teil muss Platz sein**. **Der Weg für seinen Hals muss vorher gefräst sein**, und Material in XY ist die Breite unter dem Material. Der Fräser braucht einen Schaftdurchmesser (seinen Hals), der kleiner ist als sein Durchmesser.',
    'Undercut needs an open path, the cutter goes down beyond its ends.':
        'Hinterschnitt braucht einen offenen Pfad, der Fräser fährt hinter seinen Enden nach unten.',
    "Undercut needs a cutter with a neck: T{number} has a Shank Diameter that isn't smaller than its Diameter.":
        'Hinterschnitt braucht einen Fräser mit Hals: Der Schaftdurchmesser von T{number} ist nicht kleiner als sein Durchmesser.',
    "Flank Angle in degrees, between the face at the tip and the side of the cutter: **90 for a normal cutter, e.g. 60 for a dovetail cutter**, which is widest at the tip (its diameter). A cutter for undercuts (dovetail, T-slot, slitting cutter) also needs its thinner neck as the Shank Diameter and the height of its cutting edges as the Cutter Length. Only in the CAM, the machine doesn't use it.":
        'Flankenwinkel in Grad, zwischen der Stirnfläche und der Seite des Fräsers: **90 für einen normalen Fräser, z. B. 60 für einen Schwalbenschwanzfräser**, der an der Spitze am breitesten ist (sein Durchmesser). Ein Fräser für Hinterschnitte (Schwalbenschwanz-, T-Nuten-, Schlitzfräser) braucht außerdem seinen dünneren Hals als Schaftdurchmesser und die Höhe seiner Schneiden als Schneidenlänge. Nur im CAM, die Maschine verwendet ihn nicht.',
    'An undercut needs a slitting, T-slot or dovetail cutter. Put a Tool Change to it below the import. On the Cutters page its Shank Diameter is its neck, thinner than its Diameter.':
        'Ein Hinterschnitt braucht einen Schlitz-, T-Nuten- oder Schwalbenschwanzfräser. Füge unter dem Import einen Werkzeugwechsel zu ihm ein. Auf der Seite Fräser ist sein Schaftdurchmesser der Hals, dünner als sein Durchmesser.',
    "The cutter can't get under the material from the side: the edge has no open end.":
        'Der Fräser kommt nicht von der Seite unter das Material: Die Kante hat kein offenes Ende.',
    "T{number} doesn't fit under the material here: the cutter or its neck would cut into the part. Use a cutter that is lower, smaller, or has a thinner neck.":
        'T{number} passt hier nicht unter das Material: Der Fräser oder sein Hals würde in das Teil schneiden. Verwende einen niedrigeren oder kleineren Fräser oder einen mit dünnerem Hals.',
    "The solid of the part isn't closed, the cutter can't be checked against it.":
        'Der Körper des Teils ist nicht geschlossen, der Fräser kann nicht dagegen geprüft werden.',
    'Mills the edges of the surface that lie under other material, e.g. of a dovetail or T-slot groove, from its open end. For a slitting, T-slot or dovetail cutter, mill the free part with Face first':
        'Fräst die Kanten der Fläche, die unter anderem Material liegen, z. B. einer Schwalbenschwanz- oder T-Nut, von ihrem offenen Ende aus. Für einen Schlitz-, T-Nuten- oder Schwalbenschwanzfräser, fräse den freien Teil zuerst mit Planen',
    'This cutter only gets to {distance} mm from the edge under the material (Offset), closer it would cut into the part. A thinner neck or a matching flank angle gets closer.':
        'Dieser Fräser kommt nur bis {distance} mm an die Kante unter dem Material heran (Versatz), näher würde er in das Teil schneiden. Ein dünnerer Hals oder ein passender Flankenwinkel kommt näher heran.',
    'Single Lines':
        'Einzelne Linien',
    'A click on a line or arc chooses only this one instead of its whole contour, Ctrl + click adds more or removes one. Connected ones become one path. Shift + click does the same without this box':
        'Ein Klick auf eine Linie oder einen Bogen wählt nur diese statt der ganzen Kontur, Strg + Klick fügt weitere hinzu oder entfernt eine. Verbundene werden ein Pfad. Umschalt + Klick macht dasselbe ohne dieses Kästchen',
    'Left of the line, seen along its arrow, is the part. Use Profile Right, the tool fits there.':
        'Links der Linie, in Pfeilrichtung gesehen, ist das Teil. Nimm Rechts, dort passt das Werkzeug.',
    'Right of the line, seen along its arrow, is the part. Use Profile Left, the tool fits there.':
        'Rechts der Linie, in Pfeilrichtung gesehen, ist das Teil. Nimm Links, dort passt das Werkzeug.',
    "The tool doesn't fit on this side of the line, it would cut into the part. Choose the other side or a smaller tool.":
        'Das Werkzeug passt auf dieser Seite der Linie nicht, es würde in das Teil schneiden. Wähle die andere Seite oder ein kleineres Werkzeug.',
    'Adaptive Clearing':
        'Adaptives Räumen',
    'Adaptive Clearing: the tool steers along the material so that **its load always stays the same**, with the whole **Step Z** of the tool as depth and a small side step (cutting cross-section / depth). It uses the whole cutting edge and never cuts with its full width, except in narrow places, which it clears in shallow layers. Off: rings from the middle to the walls. **The tool has to be able to cut Step Z deep**, check it in the tool data. With the same tool data it is usually not faster than the rings: it pays off when the tool gets a larger cutting cross-section or feed for it, which it can take because the load has no peaks. The simulation shows how long both take.':
        'Adaptives Räumen: Das Werkzeug wird so am Material entlang gesteuert, dass **seine Belastung immer gleich bleibt**, mit der ganzen **Zustellung Z** des Werkzeugs als Tiefe und einer kleinen seitlichen Zustellung (Schnittquerschnitt / Tiefe). Es nutzt die ganze Schneide und fräst nie mit voller Breite, außer an engen Stellen, die es in flachen Schichten räumt. Aus: Ringe von der Mitte zu den Wänden. **Das Werkzeug muss so tief wie seine Zustellung Z fräsen können**, prüfe das in den Werkzeugdaten. Mit denselben Werkzeugdaten ist es meist nicht schneller als die Ringe: Es lohnt sich, wenn das Werkzeug dafür einen größeren Schnittquerschnitt oder Vorschub bekommt, was es verträgt, weil die Belastung keine Spitzen hat. Die Simulation zeigt, wie lange beides dauert.',
    'Adaptive Clearing needs the Python package numba.':
        'Adaptives Räumen braucht das Python-Paket numba.',
    "Adaptive Clearing needs Numba, which doesn't work here: {error}":
        'Adaptives Räumen braucht Numba, das hier nicht funktioniert: {error}',
    'The pocket is too large for Adaptive Clearing with this tool. Use a larger tool or one with a larger cutting cross-section, or turn it off.':
        'Die Tasche ist für das adaptive Räumen mit diesem Werkzeug zu groß. Nimm ein größeres Werkzeug oder eines mit größerem Schnittquerschnitt, oder schalte es aus.',
    'This is not a STEP file.':
        'Das ist keine STEP-Datei.',
    'STEP files need the Python package cadquery-ocp-novtk (see requirements.txt).':
        'STEP-Dateien brauchen das Python-Paket cadquery-ocp-novtk (siehe requirements.txt).',
    'The STEP file is damaged.':
        'Die STEP-Datei ist beschädigt.',
    'The STEP file holds no part.':
        'Die STEP-Datei enthält kein Teil.',
    '**The part is milled from above, turn the side to mill up with the rotations around X and Y.** Its layers are the heights of the floors and lower wall edges, measured from its top. The 3D view shows the whole part while it is selected.':
        '**Das Teil wird von oben gefräst, drehe die zu fräsende Seite mit den Drehungen um X und Y nach oben.** Seine Ebenen sind die Höhen der Böden und unteren Wandkanten, gemessen von seiner Oberseite. Die 3D-Ansicht zeigt das ganze Teil, solange es ausgewählt ist.',
    'This floor has a side without a wall. The pocket stops at its edge, so material stays in the corners there. Face instead of Pocket goes over the open sides.':
        'Dieser Boden hat eine Seite ohne Wand. Die Tasche hört an seiner Kante auf, dort bleibt in den Ecken Material stehen. Planen statt Tasche geht über die offenen Seiten hinaus.',
    'Rotation around X':
        'Drehung um X',
    'Rotation around Y':
        'Drehung um Y',
    'Rotation around Z':
        'Drehung um Z',
    'Rotation around X: turns the part around the X axis, in degrees (right hand rule). **The side that is up then gets milled**, its contours are found again. X is turned first, then Y, then Z. 180 turns it upside down. With the Reference Point Lower Left it stays at its place.':
        'Drehung um X: dreht das Teil um die X-Achse, in Grad (Rechte-Hand-Regel). **Gefräst wird dann die Seite, die oben liegt**, ihre Konturen werden neu gesucht. Zuerst wird um X gedreht, dann um Y, dann um Z. 180 stellt es auf den Kopf. Mit dem Bezugspunkt Unten links bleibt es an seinem Platz.',
    'Rotation around Y: turns the part around the Y axis, in degrees (right hand rule), after the rotation around X. **The side that is up then gets milled**, its contours are found again.':
        'Drehung um Y: dreht das Teil um die Y-Achse, in Grad (Rechte-Hand-Regel), nach der Drehung um X. **Gefräst wird dann die Seite, die oben liegt**, ihre Konturen werden neu gesucht.',
    'Nothing of the part can be milled from above in this orientation: it has no flat floors or vertical walls there. Turn it with the rotations around X and Y.':
        'In dieser Lage lässt sich nichts am Teil von oben fräsen: Es hat dort keine ebenen Böden oder senkrechten Wände. Drehe es mit den Drehungen um X und Y.',
    'Face':
        'Planen',
    'Mills the surface inside each contour flat. Face Surface, a rectangle that reaches past the edges. For a STEP part with walls or other material beside the surface a Contour Pocket over its open sides':
        'Fräst die Fläche in jeder Kontur eben. Planfräsen, ein Rechteck, das über die Kanten hinausgeht. Bei einem STEP-Teil mit Wänden oder anderem Material neben der Fläche eine Konturtasche über ihre offenen Seiten',
    "The tool doesn't fit beside this surface, it would cut into the part. Use a smaller tool.":
        'Das Werkzeug passt nicht neben diese Fläche, es würde in das Teil schneiden. Nimm ein kleineres Werkzeug.',
    "The open sides of this surface can't be lengthened for the tool.":
        'Die offenen Seiten dieser Fläche lassen sich nicht für das Werkzeug verlängern.',
    'Operation {number}: {name}':
        'Aufspannung {number}: {name}',
    'Operation':
        'Aufspannung',
    'The selected cycles belong to several operations. The part is clamped again between them, select only cycles of one.':
        'Die ausgewählten Zyklen gehören zu mehreren Aufspannungen. Dazwischen wird das Teil umgespannt, wähle nur Zyklen von einer aus.',
    'operation {number} of the program':
        'Aufspannung {number} des Programms',
    'Clamp the part for operation {number} and set its zero first.':
        'Spanne zuerst das Teil für Aufspannung {number} und setze ihren Nullpunkt.',
    'Shift all Cycles of this Operation':
        'Alle Zyklen dieser Aufspannung verschieben',
    'Rotate all Cycles of this Operation':
        'Alle Zyklen dieser Aufspannung drehen',
    'Stock (new Operation)':
        'Rohteil (neue Aufspannung)',
    'Size from Part...':
        'Größe aus Teil...',
    'Sets the size of the stock to the imported part with the margins you choose':
        'Setzt die Größe des Rohteils auf das importierte Teil mit den Rändern, die du wählst',
    'Margin at the Sides':
        'Rand an den Seiten',
    'Margin above':
        'Rand oben',
    'Margin below':
        'Rand unten',
    'Send Operation {number}':
        'Aufsp. {number} senden',
    'Send All Operations':
        'Alle senden',
    'Run all operations in one job, with all parts clamped at their datums. They take turns, so that the tool is changed as rarely as possible':
        'Alle Aufspannungen in einem Auftrag ausführen, alle Teile sind an ihren Nullpunkten gespannt. Sie wechseln sich ab, sodass das Werkzeug so selten wie möglich gewechselt wird',
    'Only one operation has cycles that mill, send it on its own.':
        'Nur eine Aufspannung hat Zyklen, die fräsen, sende sie einzeln.',
    "The machine doesn't report its highest Z.":
        'Die Maschine meldet ihre höchste Z-Position nicht.',
    'operation {number} ({cycles})':
        'Aufspannung {number} ({cycles})',
    'Run all operations in one job?':
        'Alle Aufspannungen in einem Auftrag ausführen?',
    'Tools put in: {count}. The order (operation and its cycles):':
        'Eingesetzte Werkzeuge: {count}. Die Reihenfolge (Aufspannung und ihre Zyklen):',
    'All parts have to be clamped at these zeros:':
        'Alle Teile müssen an diesen Nullpunkten gespannt sein:',
    '{stock}: Datum {number}, machine coordinates X{x} Y{y} Z{z}':
        '{stock}: Nullpunkt {number}, Maschinenkoordinaten X{x} Y{y} Z{z}',
    'Between the parts the tool goes up to the highest Z. The simulation shows one operation at a time: check yourself that tool and spindle clear the other parts and the clamps.':
        'Zwischen den Teilen fährt das Werkzeug auf die höchste Z-Position. Die Simulation zeigt immer nur eine Aufspannung: Prüfe selbst, dass Werkzeug und Spindel an den anderen Teilen und den Spannmitteln vorbeikommen.',
    'For another tool the machine goes up and waits for Resume.':
        'Für ein anderes Werkzeug fährt die Maschine hoch und wartet auf Fortsetzen.',
    "The macros on the machine are older: it doesn't stop for changing the tool. Copy Tool.cfg and macros.cfg to the machine and restart Klipper.":
        'Die Makros auf der Maschine sind älter: Sie hält zum Wechseln des Werkzeugs nicht an. Kopiere Tool.cfg und macros.cfg auf die Maschine und starte Klipper neu.',
    'Put in {tool}':
        'Setze {tool} ein',
    'Put in T{number}, then Resume':
        'T{number} einsetzen, dann Fortsetzen',
    'Diameter {value} mm':
        'Durchmesser {value} mm',
    'Length {value} mm':
        'Länge {value} mm',
    'The job goes on with Resume, here or in Mainsail.':
        'Der Auftrag geht mit Fortsetzen weiter, hier oder in Mainsail.',
    '{stock} uses the current zero. Choose a Datum as the Work Zero of every Stock, each part needs its own.':
        '{stock} verwendet den aktuellen Nullpunkt. Wähle an jedem Rohteil einen gespeicherten Nullpunkt als Werkstücknullpunkt, jedes Teil braucht seinen eigenen.',
    '{first} and {second} use the same Datum {number}. Each part needs its own.':
        '{first} und {second} verwenden denselben Nullpunkt {number}. Jedes Teil braucht seinen eigenen.',
    "{cycle}: a tool change in a Rotary Pattern can't be combined with other operations. Send the operations one by one.":
        '{cycle}: Ein Werkzeugwechsel in einem Drehmuster lässt sich nicht mit anderen Aufspannungen verbinden. Sende die Aufspannungen einzeln.',
    '{stock} turns the rotary axes: with A or C the other parts turn too. Check that nothing collides.':
        '{stock} dreht die Drehachsen: Mit A oder C drehen sich die anderen Teile mit. Prüfe, dass nichts kollidiert.',
    "{stock} has free G-code, e.g. a PAUSE. It runs after the same cycle as in its operation, even where the tool isn't changed there any more.":
        '{stock} hat freien G-Code, z. B. eine PAUSE. Er läuft nach demselben Zyklus wie in seiner Aufspannung, auch wenn das Werkzeug dort nicht mehr gewechselt wird.',
    "{first} and {second} overlap at their saved zeros, they can't be clamped like this at the same time.":
        '{first} und {second} überschneiden sich an ihren gespeicherten Nullpunkten, so können sie nicht gleichzeitig gespannt sein.',
}
