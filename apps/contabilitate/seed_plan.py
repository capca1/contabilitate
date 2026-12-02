"""Planul de Conturi General conform OMFP 1802/2014 (conturi sintetice comune tuturor firmelor)."""

# Format: (cod, denumire, tip) — clasa se deduce automat din prima cifră a codului.
CONTURI_STANDARD_OMFP = [
    # Clasa 1 — Capitaluri, rezerve, rezultat, împrumuturi pe termen lung
    ('1011', 'Capital subscris nevărsat', 'P'),
    ('1012', 'Capital subscris vărsat', 'P'),
    ('1041', 'Prime de emisiune', 'P'),
    ('1061', 'Rezerve legale', 'P'),
    ('1068', 'Alte rezerve', 'P'),
    ('1171', 'Rezultatul reportat reprezentând profitul nerepartizat sau pierderea neacoperită', 'B'),
    ('1174', 'Rezultatul reportat provenit din corectarea erorilor contabile', 'B'),
    ('121', 'Profit sau pierdere', 'B'),
    ('129', 'Repartizarea profitului', 'A'),
    ('1511', 'Provizioane pentru litigii', 'P'),
    ('1621', 'Credite bancare pe termen lung', 'P'),
    ('167', 'Alte împrumuturi și datorii asimilate', 'P'),
    ('1682', 'Dobânzi aferente creditelor bancare pe termen lung', 'P'),

    # Clasa 2 — Imobilizări
    ('205', 'Concesiuni, brevete, licențe, mărci comerciale, drepturi și active similare', 'A'),
    ('208', 'Alte imobilizări necorporale', 'A'),
    ('2111', 'Terenuri', 'A'),
    ('212', 'Construcții', 'A'),
    ('2131', 'Echipamente tehnologice (mașini, utilaje și instalații de lucru)', 'A'),
    ('2132', 'Aparate și instalații de măsurare, control și reglare', 'A'),
    ('2133', 'Mijloace de transport', 'A'),
    ('214', 'Mobilier, aparatură birotică, echipamente de protecție și alte active corporale', 'A'),
    ('231', 'Imobilizări corporale în curs de execuție', 'A'),
    ('2678', 'Alte creanțe imobilizate (garanții)', 'A'),
    ('2805', 'Amortizarea concesiunilor, brevetelor, licențelor și altor drepturi', 'P'),
    ('2808', 'Amortizarea altor imobilizări necorporale', 'P'),
    ('2812', 'Amortizarea construcțiilor', 'P'),
    ('2813', 'Amortizarea instalațiilor și mijloacelor de transport', 'P'),
    ('2814', 'Amortizarea altor imobilizări corporale', 'P'),

    # Clasa 3 — Stocuri și producție în curs de execuție
    ('301', 'Materii prime', 'A'),
    ('3021', 'Materiale auxiliare', 'A'),
    ('3022', 'Combustibili', 'A'),
    ('3024', 'Piese de schimb', 'A'),
    ('3028', 'Alte materiale consumabile', 'A'),
    ('303', 'Materiale de natura obiectelor de inventar', 'A'),
    ('327', 'Mărfuri în curs de aprovizionare', 'A'),
    ('345', 'Produse finite', 'A'),
    ('371', 'Mărfuri', 'A'),
    ('378', 'Diferențe de preț la mărfuri', 'B'),
    ('381', 'Ambalaje', 'A'),

    # Clasa 4 — Conturi de terți
    ('401', 'Furnizori', 'P'),
    ('403', 'Efecte de plătit', 'P'),
    ('404', 'Furnizori de imobilizări', 'P'),
    ('408', 'Furnizori — facturi nesosite', 'P'),
    ('4091', 'Furnizori — debitori pentru cumpărări de bunuri de natura stocurilor', 'A'),
    ('4092', 'Furnizori — debitori pentru prestări de servicii', 'A'),
    ('4111', 'Clienți', 'A'),
    ('4118', 'Clienți incerți sau în litigiu', 'A'),
    ('413', 'Efecte de primit de la clienți', 'A'),
    ('418', 'Clienți — facturi de întocmit', 'A'),
    ('419', 'Clienți — creditori (avansuri încasate)', 'P'),
    ('421', 'Personal — salarii datorate', 'P'),
    ('421.MANDAT', 'Remunerații mandat administrator', 'P'),
    ('423', 'Personal — ajutoare materiale datorate', 'P'),
    ('425', 'Avansuri acordate personalului', 'A'),
    ('426', 'Drepturi de personal neridicate', 'P'),
    ('427', 'Rețineri din salarii datorate terților', 'P'),
    ('4281', 'Alte datorii în legătură cu personalul', 'P'),
    ('4282', 'Alte creanțe în legătură cu personalul', 'A'),
    ('4315', 'Contribuția de asigurări sociale (CAS)', 'P'),
    ('4316', 'Contribuția de asigurări sociale de sănătate (CASS)', 'P'),
    ('436', 'Contribuția asiguratorie pentru muncă (CAM)', 'P'),
    ('4381', 'Alte datorii sociale', 'P'),
    ('4411', 'Impozitul pe profit', 'P'),
    ('4418', 'Impozitul pe venit (microîntreprindere)', 'P'),
    ('4423', 'TVA de plată', 'P'),
    ('4424', 'TVA de recuperat', 'A'),
    ('4426', 'TVA deductibilă', 'A'),
    ('4427', 'TVA colectată', 'P'),
    ('4428', 'TVA neexigibilă', 'B'),
    ('444', 'Impozitul pe venituri de natura salariilor', 'P'),
    ('446', 'Alte impozite, taxe și vărsăminte asimilate', 'P'),
    ('447', 'Fonduri speciale — taxe și vărsăminte asimilate', 'P'),
    ('4481', 'Alte datorii față de bugetul statului', 'P'),
    ('4482', 'Alte creanțe privind bugetul statului', 'A'),
    ('4551', 'Acționari/asociați — conturi curente', 'P'),
    ('4558', 'Acționari/asociați — dobânzi la conturi curente', 'P'),
    ('456', 'Decontări cu acționarii/asociații privind capitalul', 'B'),
    ('457', 'Dividende de plată', 'P'),
    ('4581', 'Decontări din operațiuni în participație — pasiv', 'P'),
    ('461', 'Debitori diverși', 'A'),
    ('462', 'Creditori diverși', 'P'),
    ('463', 'Creanțe reprezentând dividende repartizate în cursul exercițiului financiar', 'A'),
    ('471', 'Cheltuieli înregistrate în avans', 'A'),
    ('472', 'Venituri înregistrate în avans', 'P'),
    ('473', 'Decontări din operațiuni în curs de clarificare', 'B'),

    # Clasa 5 — Conturi de trezorerie
    ('5081', 'Alte titluri de plasament', 'A'),
    ('5112', 'Cecuri de încasat', 'A'),
    ('5113', 'Efecte de încasat', 'A'),
    ('5121', 'Conturi la bănci în lei', 'A'),
    ('5124', 'Conturi la bănci în valută', 'A'),
    ('5125', 'Sume în curs de decontare', 'A'),
    ('5186', 'Dobânzi de plătit', 'P'),
    ('5187', 'Dobânzi de încasat', 'A'),
    ('5191', 'Credite bancare pe termen scurt', 'P'),
    ('5311', 'Casa în lei', 'A'),
    ('5314', 'Casa în valută', 'A'),
    ('5328', 'Alte valori (tichete, timbre)', 'A'),
    ('5411', 'Acreditive în lei', 'A'),
    ('542', 'Avansuri de trezorerie', 'A'),
    ('581', 'Viramente interne', 'B'),

    # Clasa 6 — Conturi de cheltuieli
    ('601', 'Cheltuieli cu materiile prime', 'A'),
    ('6021', 'Cheltuieli cu materialele auxiliare', 'A'),
    ('6022', 'Cheltuieli privind combustibilii', 'A'),
    ('6024', 'Cheltuieli privind piesele de schimb', 'A'),
    ('6028', 'Cheltuieli privind alte materiale consumabile', 'A'),
    ('603', 'Cheltuieli privind materialele de natura obiectelor de inventar', 'A'),
    ('604', 'Cheltuieli privind materialele nestocate', 'A'),
    ('605', 'Cheltuieli privind energia și apa', 'A'),
    ('607', 'Cheltuieli privind mărfurile', 'A'),
    ('608', 'Cheltuieli privind ambalajele', 'A'),
    ('609', 'Reduceri comerciale primite', 'P'),
    ('611', 'Cheltuieli cu întreținerea și reparațiile', 'A'),
    ('612', 'Cheltuieli cu redevențele, locațiile de gestiune și chiriile', 'A'),
    ('613', 'Cheltuieli cu primele de asigurare', 'A'),
    ('614', 'Cheltuieli cu studiile și cercetările', 'A'),
    ('615', 'Cheltuieli cu pregătirea personalului', 'A'),
    ('621', 'Cheltuieli cu colaboratorii', 'A'),
    ('622', 'Cheltuieli privind comisioanele și onorariile', 'A'),
    ('6231', 'Cheltuieli de protocol', 'A'),
    ('6232', 'Cheltuieli de reclamă și publicitate', 'A'),
    ('624', 'Cheltuieli cu transportul de bunuri și personal', 'A'),
    ('625', 'Cheltuieli cu deplasări, detașări și transferări', 'A'),
    ('626', 'Cheltuieli poștale și taxe de telecomunicații', 'A'),
    ('627', 'Cheltuieli cu serviciile bancare și asimilate', 'A'),
    ('628', 'Alte cheltuieli cu serviciile executate de terți', 'A'),
    ('635', 'Cheltuieli cu alte impozite, taxe și vărsăminte asimilate', 'A'),
    ('641', 'Cheltuieli cu salariile personalului', 'A'),
    ('642', 'Cheltuieli cu avantajele în natură și tichetele acordate salariaților', 'A'),
    ('6458', 'Alte cheltuieli privind asigurările și protecția socială', 'A'),
    ('646', 'Cheltuieli privind contribuția asiguratorie pentru muncă', 'A'),
    ('654', 'Pierderi din creanțe și debitori diverși', 'A'),
    ('6581', 'Despăgubiri, amenzi și penalități', 'A'),
    ('6582', 'Donații acordate', 'A'),
    ('6583', 'Cheltuieli privind activele cedate și alte operațiuni de capital', 'A'),
    ('6584', 'Cheltuieli cu sumele sau bunurile acordate ca sponsorizări', 'A'),
    ('6588', 'Alte cheltuieli de exploatare', 'A'),
    ('665', 'Cheltuieli din diferențe de curs valutar', 'A'),
    ('666', 'Cheltuieli privind dobânzile', 'A'),
    ('667', 'Cheltuieli privind sconturile acordate', 'A'),
    ('668', 'Alte cheltuieli financiare', 'A'),
    ('6811', 'Cheltuieli de exploatare privind amortizarea imobilizărilor', 'A'),
    ('691', 'Cheltuieli cu impozitul pe profit', 'A'),
    ('698', 'Cheltuieli cu impozitul pe venit și cu alte impozite care nu apar în elementele de mai sus', 'A'),

    # Clasa 7 — Conturi de venituri
    ('7015', 'Venituri din vânzarea produselor finite', 'P'),
    ('704', 'Venituri din servicii prestate', 'P'),
    ('705', 'Venituri din studii și cercetări', 'P'),
    ('706', 'Venituri din redevențe, locații de gestiune și chirii', 'P'),
    ('707', 'Venituri din vânzarea mărfurilor', 'P'),
    ('708', 'Venituri din activități diverse', 'P'),
    ('709', 'Reduceri comerciale acordate', 'A'),
    ('711', 'Venituri aferente costurilor stocurilor de produse', 'B'),
    ('7411', 'Venituri din subvenții de exploatare aferente cifrei de afaceri', 'P'),
    ('7581', 'Venituri din despăgubiri, amenzi și penalități', 'P'),
    ('7583', 'Venituri din vânzarea activelor și alte operațiuni de capital', 'P'),
    ('7588', 'Alte venituri din exploatare', 'P'),
    ('765', 'Venituri din diferențe de curs valutar', 'P'),
    ('766', 'Venituri din dobânzi', 'P'),
    ('767', 'Venituri din sconturi obținute', 'P'),
    ('768', 'Alte venituri financiare', 'P'),
]


def asigura_plan_general(ContContabil=None) -> int:
    """Creează idempotent conturile standard OMFP 1802/2014 în planul comun (`firma=None`)."""
    if ContContabil is None:
        from .models import ContContabil as _Cont
        ContContabil = _Cont

    existing = set(
        ContContabil.objects.filter(firma__isnull=True).values_list('cod', flat=True)
    )
    de_creat = []
    for cod, denumire, tip in CONTURI_STANDARD_OMFP:
        if cod in existing:
            continue
        clasa = int(cod[0])
        de_creat.append(
            ContContabil(
                firma=None,
                cod=cod,
                denumire=denumire,
                clasa=clasa,
                tip=tip,
                este_sistem=True,
                activ=True,
            )
        )
    if de_creat:
        ContContabil.objects.bulk_create(de_creat)
    return len(de_creat)
