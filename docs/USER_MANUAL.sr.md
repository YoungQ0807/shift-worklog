# Radni dnevnik · Uputstvo za upotrebu
[中文](USER_MANUAL.md) · [Srpski](USER_MANUAL.sr.md) · [English](USER_MANUAL.en.md)

> Za radnike u pogonu koji koriste sistem: članove ekipa, šefove smena, zamenike šefova i administratore.
> Za instalaciju, ažuriranje, pravljenje i vraćanje rezervnih kopija pogledajte vodič za instalaciju: [中文](../deploy/windows/README.md) · [Srpski](../deploy/windows/README.sr.md) · [English](../deploy/windows/README.en.md).
> Za programere (i AI) pogledajte [AI_GUIDE.md](AI_GUIDE.md).

**Zamene i slanje van mreže**　Posle smene vaša ekipa dobija zadatak u prvoj narednoj smeni. Za odsustvo, bolovanje ili izostanak odredite zamenu ili ispravite prisustvo. Obe ekipe moraju biti aktivne tokom celog perioda. Nacrti se šalju u prvobitni pogon. Za staru automatsku rezervaciju bez pogona izaberite prvobitni pogon i potvrdite slanje u listi za sinhronizaciju. Nacrt ostaje ako pogon nije dostupan.

---

## Sadržaj

1. [Šta sistem može](#1-šta-sistem-može)
2. [Otvaranje sistema i instalacija na telefon](#2-otvaranje-sistema-i-instalacija-na-telefon)
3. [Prijava](#3-prijava)
4. [Pregled strana](#4-pregled-strana)
5. [Članovi ekipe: svakodnevni rad](#5-članovi-ekipe-svakodnevni-rad)
6. [Šefovi smena i zamenici: raspodela posla i primopredaja](#6-šefovi-smena-i-zamenici-raspodela-posla-i-primopredaja)
7. [Projekti i periodični obilasci](#7-projekti-i-periodični-obilasci)
8. [Prisustvo, promene smena i prekovremeni rad](#8-prisustvo-promene-smena-i-prekovremeni-rad)
9. [Raspored](#9-raspored)
10. [Oprema](#10-oprema)
11. [Administratori](#11-administratori)
12. [Više pogona (za celu fabriku)](#12-više-pogona-za-celu-fabriku)
13. [Kada nema mreže](#13-kada-nema-mreže)
14. [Česta pitanja](#14-česta-pitanja)

---

## 1. Šta sistem može

- **Beleži rad u svakoj smeni.** Svaki posao unesite kao zadatak. Napišite šta je urađeno, ko je radio i kada je posao počeo i završen. Slikajte kao dokaz.
- **Predaje posao sledećoj smeni.** Opcijom „Predaj" jednim klikom predajete nezavršene zadatke. Sledeća smena odmah na početnoj strani vidi primljene zadatke.
- **Radi na tri jezika.** Pišite na kineskom, srpskom ili engleskom. Sistem automatski prevodi na druga dva jezika i prikazuje sva tri.
- **Pokazuje ko je na smeni.** Iz rasporeda se vidi koja ekipa radi, koja je sledeća i ko je zauzet.
- **Vodi projekte i periodične obilaske.** Veće poslove podelite na podprojekte i dodelite različitim ekipama. Redovne provere se automatski dodeljuju kada dođe vreme.
- **Radi na telefonu i bez mreže.** I tamo gde je Wi-Fi slab možete uneti, započeti i završiti zadatke. Šalju se automatski kada se veza vrati.
- **Čuva zapis o svakoj izmeni.** Administrator vidi ko je šta promenio i kada. Zapisi se ne mogu menjati ni brisati.

Kliknite na bilo koji zapis da ga otvorite. Zadatak otvara detalje zadatka. Sve ostalo (delovi opreme, rezervni delovi, upozorenja o delovima, ljudi, podešavanja itd.) otvara „Detalji izmene", gde se vidi sve što je promenjeno, i ono što je zapisano pri dodavanju ili brisanju. Ako zapis još postoji, dugme „Otvori: …" dole desno prikazuje njegovo sadašnje stanje. Za lozinke, ključeve i adrese servera piše samo „izmenjeno".

## 2. Otvaranje sistema i instalacija na telefon

- U pregledaču na računaru u pogonu ili na telefonu otvorite adresu koju vam je dao administrator (na primer, `https://192.168.1.10`).
- **Na Android telefonu preporučuje se aplikacija** (od verzije 1.0.4 ikona i naziv su MICA). U pregledaču otvorite `http://server/app.apk`, preuzmite aplikaciju i instalirajte je. Pri prvom pokretanju aplikacija traži servere na fabričkoj Wi-Fi mreži. Dodirnite pronađeni server da se povežete. Ako ga ne pronađe, pod „Ili unesite adresu ručno" unesite adresu koju koristite u pregledaču na računaru i dodirnite „Poveži". **Sertifikat nije potreban.** Od verzije 1.0.5 aplikacija može da preuzima datoteke (PDF, Excel i dr.): čuvaju se na telefonu u fascikli „Preuzimanja / MICA”, a zatim možete dodirnuti „Otvori”. Na starijoj verziji prvo izaberite „Proveri ažuriranje”. Posle ažuriranja sistema nema potrebe da ponovo instalirate aplikaciju. Kada izađe nova verzija aplikacije, u obaveštenju dodirnite „Ažuriraj". Aplikacija će preuzeti verziju. Zatim u prozoru za instalaciju dodirnite „Instaliraj". Prvi put pratite uputstvo da dozvolite „Instaliranje nepoznatih aplikacija". Ako izaberete „Kasnije", obaveštenje za tu verziju više neće iskakati. U meniju uvek možete izabrati „Proveri ažuriranje". Ako se promeni adresa servera, otvorite meni → „Adresa servera (aplikacija)". Dugme za povratak na telefonu prvo zatvara otvorenu uvećanu sliku, detalje zadatka ili projekta ili iskačući prozor. Ako ništa nije otvoreno, vraća na prethodnu stranu. Kad stignete do prve strane, pojavi se poruka „Pritisnite „nazad” još jednom za izlaz". Pritisnite dugme ponovo u roku od 2 sekunde da se vratite na početni ekran telefona. Uvećanu sliku zumirate širenjem ili skupljanjem dva prsta, a pomerate je jednim prstom. Ispod su i dugmad za uvećavanje, smanjivanje i okretanje. Aplikacija ne preuzima Excel izvoz. Za izvoz koristite računar.
- **Prvo korišćenje u pregledaču (iPhone ili računar).** Po uputstvu administratora jednom instalirajte korenski sertifikat. Na adresi `http://server/install` su uputstva sa slikama na kineskom, srpskom i engleskom. Posle toga pregledač više ne prikazuje „Nije bezbedno".
- **Dodavanje na početni ekran.**
  - Android Chrome: meni → „Dodaj na početni ekran".
  - iPhone Safari: dugme za deljenje → „Dodaj na početni ekran".
  - Posle instalacije otvorite sistem sa početnog ekrana kao i druge aplikacije.
- **Promena jezika.** Gore desno izaberite 中文 / Srpski / English. Na telefonu otvorite „Još".
- **Dnevni / noćni prikaz.** Kliknite na ikonu sunca ili meseca gore desno (na telefonu „Još” → „Uključi noćni prikaz”). Izbor se pamti na ovom uređaju. Dok ne izaberete, pregledne table su tamne, a radne strane svetle.
- Kad postoji nova verzija, gore desno se pojavi obaveštenje. Dodirnite „Osveži". Strana čeka da je sami osvežite da ne izgubite ono što unosite.

## 3. Prijava

**Ako fabrika ima više pogona**, adresa odmah otvara stranu za prijavu prvog pogona (Pogon EMM); naziv pogona je iznad prijave. Ekipni nalozi drugih pogona biraju „Promeni pogon” i svoj pogon u „Pogoni fabrike”; telefon to pamti. Ko se prijavljuje korisničkim imenom ili brojem ne bira ništa i posle prijave ulazi u svoj pogon.

Postoje dva načina prijave.

| Način | Ko ga koristi | Kako se prijavljuje |
|---|---|---|
| **„Nalog za rukovodstvo"** | Administratori, šefovi smena, zamenici šefova i slične uloge | Unesite „Korisničko ime / matični broj" i lozinku. Možete koristiti korisničko ime ili broj radnika. Ako je broj upisan pri dodavanju radnika, on je i podrazumevano korisničko ime. U spisku radnika pod „Nalog" možete staviti ime koje se lako pamti (na primer, dejan). Broj radnika i dalje važi za prijavu. |
| **„Lični nalog"** | Članovi ekipe | Izaberite svoju ekipu → dodirnite svoju sliku → unesite ličnu lozinku. Prikazuju se samo ekipe trenutnog pogona. |

- **Prva prijava.** Koristite „Lozinka" koju je postavio administrator. Piše na dnu strane za prijavu ako je administrator nije sakrio. Da biste nastavili, **prvo promenite lozinku**. Nova lozinka mora da se razlikuje od početne.
- **Jezik.** Izaberite jezik gore desno na strani za prijavu. Sistem koristi i pamti jezik koji izaberete pri prvoj prijavi. Sledeći put ga automatski koristi. Posle prijave promenite jezik desno u gornjoj traci na računaru. Na telefonu je izbor u prvom redu menija „Još".
  - Lozinka za nalog rukovodstva ima najmanje 6 znakova.
  - Lozinka za lični nalog ima najmanje 4 znaka i može sadržati engleska slova, cifre ili njihovu kombinaciju. Pri prijavi, promeni ili resetovanju lozinke na telefonu možete prebacivati tastaturu između slova i cifara.
- Posle 5 pogrešnih unosa zaredom, nalog se zaključava na 10 minuta. Ostali mogu da nastave da rade. Ako je hitno, tražite da administrator otključa nalog.
- Ako zaboravite lozinku, tražite da je šef smene ili administrator resetuje. Pri sledećoj prijavi prvo je promenite.
- **Lični nalog** se automatski odjavljuje posle 30 minuta bez aktivnosti. Ako više ljudi koristi isti telefon, u meniju izaberite „Promeni osobu".
- Za promenu lozinke otvorite meni gore desno (na telefonu pod „Još") → „Promena lozinke".

## 4. Pregled strana

Na računaru koristite gornju traku. Redosled u gornjoj traci: Početna, Zadaci, Projekti, Oprema, Rezervni delovi…, a „Ljudi i raspored" je na kraju (prikazuje se samo ono za šta imate pravo). Na telefonu su dole kartice „Početna" / „Zadaci" / „Projekti" / „Oprema". Ostale strane (rezervni delovi, ljudi i raspored…) su u meniju „Još".

| Strana | Šta prikazuje | Ko može da je vidi |
|---|---|---|
| „Početna" | Upozorenja o kašnjenju, trenutnu i sledeću smenu, stanje radnika i primopredaju | Svi |
| „Zadaci" | Spisak zadataka, pretragu, filtere i dodavanje zadataka | Svi (članovi vide samo zadatke svoje ekipe i one u kojima učestvuju) |
| „Ljudi i raspored" | Tri kartice: **„Prisustvo"** (ko koju smenu radi kog dana, odsustva, zamene, prekovremeni rad), **„Raspored"** („Promena smene ekipe"; desno pod „Podešavanja" su „Ekipe", „Vreme smena" i praznici) i **„Radnici"** | „Prisustvo" i „Raspored" vide svi (prava određuju šta mogu da menjaju); „Radnici" samo uz pravo na spisak radnika (šef smene tu resetuje lozinke članova) |
| „Projekti" | „Projekti" / „Periodični obilasci" / „Plan remonta" | Svi |
| „Oprema" | Spisak opreme i zadatke po opremi | Svi |
| „Rezervni delovi" | Delove, zahteve za potvrdu, promene zaliha, nepravilnosti i Excel | Osobe sa pravom pregleda, za trenutni pogon |
| „Topologija" (padajući meni) | „Topologija mreže": mrežni uređaji, veze i trase optike cele fabrike; „Topologija video-nadzora": kamere, svičevi, IP adrese i fotografije | Svi mogu da gledaju; za izmene treba posebno pravo |
| „MPP MES" | Šema procesa, trenutne vrednosti, trendovi i alarmi (samo pregled, vidi 10.5) | Osobe sa pravom za MPP MES |
| „Upravljanje" (padajući meni) | „Uloge i prava", „Obuka i testovi", „Podešavanje menija"…; na dnu, pod „Upravljanje sistemom (cela firma)", su „Podešavanja", „Nalozi i prava", „Rečnik", „Evidencija izmena" i „Povratne informacije" | Administratori sistema (administrator grupe vidi samo ono za šta ima pravo, bez „Upravljanje sistemom") |

> Kad ima više pogona, trenutni pogon piše u gornjoj traci pored naziva sistema. Početna strana, primopredaja, zadaci, prisustvo, raspored, projekti, obilasci i oprema prikazuju podatke samo za trenutni pogon (vidi odeljak 12).

> Šta ko može da radi određuje „Uloge i prava" (vidi [11.2](#112-uloge-i-prava)). U nastavku su opisana podrazumevana podešavanja.

### 4.1 Pravila prikaza
- Za problem ili predlog kliknite ikonu „Povratne informacije” gore desno (na telefonu i pod „Još”), vidi [5.7](#57-povratne-informacije).
- Kolona „Radnje" je skroz desno u tabeli. Na računaru su sva dugmad u jednom redu. Na telefonu se vidi jedno ili dva najčešće korišćena dugmeta. Za ostala dodirnite „⋯". Crveno dugme „Obriši" uvek je poslednje.
- Na telefonu su dugmad pri vrhu strane iste širine, po dva u redu.
- **Na računaru možete raditi tastaturom** (uputstvo: ikona tastature gore desno, pored „Povratne informacije”):
  - **Strelice**: kretanje kroz liste i tabele (zadaci, projekti, prisustvo, raspored, radnici) i levo/desno između dugmadi. Kad se strana otvori, ↓ vodi pravo u listu.
  - **Enter**: otvara izabranu stavku ili pritiska izabrano dugme. U polju malog prozora čuva unos.
  - **Ctrl + Enter**: čuva veliki obrazac (na primer novi zadatak) ili dodaje belešku u dnevnik smene. U polju sa više redova sam Enter prelazi u novi red.
  - **Esc** zatvara prozor, **Tab** vodi na sledeće polje, **razmak** štiklira. Kod izbora jedne opcije strelice samo pomeraju, a razmak ili Enter bira; brojeve ukucajte, strelice ih ne menjaju.
  - **MPP MES (WinCC) šeme**: strelice vode od uređaja do uređaja, Enter prikazuje podatke, još jedan Enter dijagram, Esc vraća korak nazad. Page Up / Page Down menja šemu, + − 0 menja razmeru, / traži uređaj. Celo uputstvo je na ikonici tastature gore desno na toj strani.
  - Kod brisanja, završavanja zadatka i ulaza/izlaza rezervnih delova prvo je izabrano „Otkaži”. Pritisnite → do dugmeta za potvrdu, pa Enter. Tako nema slučajne potvrde.
- Kalendar smena na telefonu prikazuje smene jednim znakom (na kineskom: 白 / 中 / 夜 / 休, na srpskom: 1 / 2 / 3 / /, kao u fabričkoj tabeli prisustva). Dodirnite i držite da vidite pun naziv.

## 5. Članovi ekipe: svakodnevni rad

Članovi po podrazumevanim pravima mogu da vide zadatke svoje ekipe, da **započnu i završe zadatke u kojima učestvuju** i da **dodaju slike** na te zadatke.

### 5.1 Pronalaženje svojih zadataka
- U donjem delu početne strane je „Primopredaja" sa listama „Predato od prethodne smene", „Zadaci smene", „Završeno u ovoj smeni" i „Završeno u prethodnoj smeni" – iste četiri liste za svaku ekipu. Oko promene smene, dok prethodna smena još nije predala poslove iz projekata, na vrhu se pojavljuje i lista „Za preuzimanje" (poglavlje 7).
- Dodirnite karticu smene pri vrhu početne strane da vidite ko je na smeni i pronađete zadatke na kojima radite. U naslovu pregleda pišu datum i smena, na primer „11-25 Treća smena – stanje radnika".
- Na vrhu strane „Zadaci" birajte **„Moji zadaci" / „Zadaci ekipe"**. „Moji zadaci" prikazuje zadatke koje vodite ili u kojima učestvujete. Taj prikaz se prvi otvara članovima. „Zadaci ekipe" prikazuje zadatke vaše ekipe. Tu u polju „Radnik (svi)" možete da izaberete radnika i vidite koje je zadatke vodio ili u kojima je učestvovao. Upišite ime da ga pronađete. Možete i da pretražujete zadatke i filtrirate ih po statusu ili datumu.

### 5.2 Početak i završetak rada
1. Dodirnite karticu zadatka da otvorite detalje.
2. Kad počnete sa radom, dodirnite **„Započni"**. Status postaje „U toku", a sistem beleži vreme početka.
3. Kad završite, dodirnite **„Završi"**. U prozoru „Potvrditi da je posao završen?" možete napisati i neobavezan unos u **dnevnik smene** (na primer, „Zamenjena 3 valjka. Još 2 se čudno čuju"). Unos se automatski prevodi i ulazi u izvoz. Kad dodirnete „Završi", sistem beleži vreme završetka i ko je potvrdio.
4. Ako ste pogrešili, dok je zadatak u toku u „Još ▾" izaberite „Vrati na nije započeto".

> Kad je zadatak „Završeno", može ga menjati samo administrator.

> **Izbor vremena na telefonu.** Dodirnite polje za vreme da otvorite kalendar i birač vremena na telefonu. Izbor je kao kod podešavanja alarma i tastatura se ne otvara. Dugme „Sada" pored polja upisuje trenutno vreme. Format datuma prati jezik i region podešene na telefonu.
>
> **Na računaru je brže ukucati brojeve.** Ukucajte ih u polje za vreme. Ispod polja piše kako ih je sistem pročitao. Pritisnite Enter ili kliknite van polja da potvrdite:
> - `11300810` → 30. novembar u 08:10 (mesec, dan, sati, minuti; ako nema godine, koristi se tekuća). `202611300810` uključuje godinu. `0810` znači danas u 08:10.
> - Sistem prihvata i formate sa znakovima, kao što su `11-30 8:10` i `30.11. 8:10`. Na srpskom se `05110810` čita kao dan pa mesec, dakle 5. novembar. Na kineskom znači 11. maj. Ako menjate tekst u istom obliku u kom ga polje prikazuje (na primer `12-09 00:00` u `12-09 00:01`), uvek se čita kao mesec-dan iz polja, pa se mesec i dan ne zamenjuju ni na jednom jeziku.
> - Godina se automatski prilagođava kad početkom januara unosite posao iz decembra prošle godine ili u decembru rezervišete posao za sledeći januar.
> - Ako sistem ne razume unos (na primer, 25 sati), ispod polja se pojavi crvena poruka, a stara vrednost ostaje. Vreme i dalje možete izabrati mišem.

### 5.3 Slikanje
- U detaljima zadatka izaberite „Fotografiši" da otvorite kameru ili „Iz galerije". Na računaru izaberite datoteku.
- Slike se automatski komprimuju pre slanja. Vreme slikanja se čita iz originala i čuva.
- Možete izabrati više slika odjednom.

### 5.4 Dnevnik smene
Ispod detalja zadatka je **„Dnevnik smene"**. Tokom rada upišite belešku, na primer „Pritisak uljne pumpe 0.15 MPa, nizak. Zamenjen uložak filtera" ili „Nedostaje jedan zaptivni prsten. Čekamo magacin".
- Pišite na bilo kom od tri jezika. Sistem **automatski prevodi** na druga dva i beleži ko je pisao, u koliko sati i u kojoj smeni.
- Možete upisati više beležaka. Posle **predaje** sledeća smena vidi sve ranije beleške na novom zadatku i može da nastavi da piše.
- **📝 N** na kartici zadatka je ukupan broj beležaka o tom zadatku, uključujući ranije smene. Pri primopredaji odmah vidite da li je prethodna smena nešto upisala.
- Ako ste pogrešili, možete obrisati svoju belešku. Brisanje ostaje zabeleženo.
- Možete pisati i bez mreže. Beleška se čuva na telefonu i automatski šalje kad se veza vrati. Smena se određuje prema vremenu pisanja.
- Na završenim i predatim zadacima više se ne može pisati. Posle predaje nastavite na novom zadatku.
- Pri izvozu u Excel beleške su na posebnom listu „Dnevnik smene".

**Kartica popravke**: oko 5 minuta posle završetka zadatka sa kvarom na opremi, AI na osnovu sadržaja zadatka i dnevnika sastavlja karticu: pojava, uzrok, postupak, ishod. **Ništa se ne klikće.** Što je dnevnik jasniji, kartica je tačnija.
1. Na početnoj strani se pojavi „Kartice popravke koje čekaju vašu potvrdu”. Kliknite **„Potvrdi”**. To vide samo oni koji smeju da potvrde (na početku šef smene i zamenik za svoju smenu, administrator pogona za svoj pogon). Može i u detaljima zadatka.
2. Proverite sadržaj. **„Na osnovu čega”** pokazuje iz kog zapisa je svako polje. Uzrok koji nije naveden ostaje prazan.
3. Ako je tačno, kliknite **„Potvrdi”**; ako nije, **„Izmeni”** pa potvrdite; ako ne treba, **„Nije potrebno”**.
4. Potvrđene kartice se vide u detaljima drugih zadataka iste opreme, pod **„Ranije popravke ove opreme”**. Klik na red otvara karticu.
5. Ako je zadatak ponovo otvaran, kartica se potvrđuje ponovo. Za stare zadatke bez kartice kliknite **„Sastavi za …”**.

### 5.5 Ne razumete druge jezike?
Veliki tekst zadatka je na jeziku koji trenutno koristite u sistemu. Ispod je sitniji tekst na druga dva jezika. Oznaka „Original" pokazuje šta je osoba upisala.

### 5.6 Polaganje testa
1. Kad imate test, na vrhu početne strane stoji obaveštenje; kliknite „Na test”. Može i preko „Obuka i testovi” (na telefonu pod „Još”). Prijavite se svojim nalogom.
2. Vreme teče čim kliknete „Počni test” i **ne zaustavlja se ako izađete ili ugasite telefon**. Kad ostane 5 minuta, sat menja boju.
3. Dodirnite odgovor. Gde piše „može biti više tačnih”, možete označiti više njih. Kod dopune upišite tekst. Gore desno se menja jezik, a slika se uvećava dodirom.
4. Svaki odgovor se odmah čuva. Redosled pitanja: jedan odgovor, tačno/netačno, više odgovora, dopuna. Unutar iste vrste redosled može biti različit za svakoga.
   - **Telefon**: prevucite levo ili desno za drugo pitanje, ili „Prethodno” i „Sledeće”. Brojevi pitanja su gore; traka se prevlači, a dodir vodi na to pitanje.
   - **Računar**: posle odgovora (jedan odgovor, tačno/netačno) test sam prelazi na sledeće pitanje; brojevi su desno. Kod dopune Enter vodi na sledeću prazninu. Može i tastaturom: ↑ ↓ za kretanje, razmak za izbor, ← → za drugo pitanje.
   - Prekidač „Posle odgovora odmah na sledeće” možete sami da uključite ili isključite; na telefonu je na početku isključen.
   - Obojen broj = odgovoreno, dopola obojen = dopuna nije cela. Ako niste sigurni, dodirnite „Za kasnije” i broj dobija narandžastu tačku.
5. Bez mreže možete da nastavite; odgovori ostaju na uređaju i šalju se kad se veza vrati. **Morate se povezati pre isteka vremena**, inače se neposlati odgovori ne računaju.
6. Kliknite „Predaj”. Prikazuju se brojevi pitanja bez odgovora, nepotpunih i ostavljenih za kasnije; dodir na broj vraća na pitanje. Posle potvrde nema izmena. Kad vreme istekne, test se predaje sam.

Ako se telefon pokvari, prijavite se na drugom i kliknite „Nastavi test”; na prvom tada više ne može da se odgovara.

**Rezultat**: bodovi se vide odmah posle predaje. „Čeka proveru” znači da neku dopunu još treba da oceni čovek. U „Obuka i testovi” kliknite „Rezultat” za bodove po oblastima i komentar; **greške se vide tek kad se test završi za sve**. Da li se vide i tačni odgovori i objašnjenja, odlučuje onaj ko je sastavio test.

### 5.7 Povratne informacije
1. Kliknite ikonu „Povratne informacije” gore desno, izaberite „Problem” ili „Predlog”, napišite nekoliko rečenica i po potrebi dodajte do 5 slika, pa kliknite „Pošalji”. Pišite na svom jeziku; prevodi se automatski.
2. Trenutna strana, vaše ime i vreme dodaju se sami. Najbolje je da poruku pošaljete sa strane na kojoj je problem.
3. Status i odgovor vidite u istom prozoru pod „Moje poruke”.
4. Bez mreže slanje nije moguće. Tekst ostaje u prozoru; nemojte osvežavati stranu niti se odjavljivati, pa kliknite „Pošalji” kad se veza vrati.

## 6. Šefovi smena i zamenici: raspodela posla i primopredaja

Šefovi smena i zamenici po podrazumevanim pravima vode posao **svoje ekipe** i ekipa koje se tog dana prikazuju zajedno sa njom, na primer dnevne ekipe u prvoj smeni.

### 6.1 Početna strana
Današnji raspored prikazuje samo glavne smenske ekipe pogona kada su podešene, obično ekipe 1–4. Poslovi prve smene iz ostalih ekipa, kao što je stalna dnevna ekipa, prikazuju se uz glavnu ekipu prve smene tog dana. Zadaci, završeni rad i projekti zadržavaju postojeća prava pregleda, izvornu ekipu i autora.

Dodirnite naslov svakog odeljka da ga proširite ili skupite. Uređaj pamti stanje za vaš nalog i pogon. Posle „Završeno u ovoj smeni” nalazi se „Završeno u prethodnoj smeni”: rad završen u vremenskoj smeni neposredno pre one koju gledate, uključujući prelazak preko ponoći. To nije jučerašnji dan niti poslednja radna smena iste ekipe. Prava pregleda zadataka i projekata i dalje važe.

- **Crveno upozorenje.** Kod redovnog posla, nezavršeni zadaci stariji od 24 sata od prvog unosa ili predati najmanje 3 puta označeni su crveno na vrhu. Administrator može da promeni oba praga. Posao sa planiranim trajanjem ili remontom koristi svoj rok umesto tih pragova.
- **Kartice smena.** Prikazuju ekipe koje sada rade (zajedno ako rade istu smenu, na primer „Smena 3 + Dnevna smena") i ekipu koja preuzima sledeću smenu. U dva reda piše koliko je ljudi na smeni, zauzeto, raspoređeno ili slobodno: **👔 „Rukovodstvo"** (rukovodioci koji sada rade, vidi ispod) i **👷 „Električari"** (članovi ekipe, uz broj odsutnih i onih na pauzi).
  - Otvorite karticu smene i dodirnite oznaku statusa da vidite električare sa tim statusom. Dodirnite broj rukovodilaca da vidite rukovodioce na smeni. Ponovo dodirnite izabranu oznaku za ceo spisak. Postupak je isti na telefonu i računaru.
  - **Rukovodioci** mogu da dodele posao svim ekipama pogona. Pravo „Novi zadatak" za njihovu ulogu je „svoj pogon" ili „cela fabrika", na primer kod administratora pogona. Oni ne prate raspored ekipe. **Svakoj osobi odredite lični ciklus u „Radnici" → „Dugoročni raspored"**. Na primer, ciklus od 7 dana može biti: prva smena, prva smena, prva smena, prva smena, prva smena, slobodno, slobodno. Pomerite dan 1 za svakog da im slobodni dani budu različiti. Sistem po tom ciklusu određuje ko je na smeni. Ako neko nema raspored, u pregledu radnika se pojavljuje upozorenje. **Šef smene i zamenik šefa nisu rukovodioci**: čak i kada im „Novi zadatak" važi za ceo pogon, prikazuju se sa električarima na smeni i ulaze u broj električara.
  - Dodirnite karticu da vidite **ko je na smeni**. Na vrhu su **rukovodioci na smeni**, zatim radnici po ekipama sa slikom, stanjem i zadacima na kojima rade. Šefovi smena i zamenici su na početku svoje ekipe, sa oznakom „Šef smene" / „Zamenik".
  - **„Zauzet"** znači da osoba ima zadatak koji je u toku u smeni u kojoj radi. Ako ima samo zadatke koji još nisu započeti, stanje je **„Raspoređen"**. Ako nema takvih zadataka, stanje je **„Slobodan"**. Sva tri stanja se računaju u broj ljudi na smeni. Pri prekovremenom radu ili preklapanju posebnog radnog vremena sa drugom smenom računaju se zadaci iz obe smene. Rezervisani zadaci ulaze u obračun od vremena prikaza.
  - Nezavršeni zadaci iz ranijih smena označeni su crvenim tekstom **„Zaostalo: N"**. Dodirnite ga da vidite do pet zadataka, pa dodirnite zadatak da otvorite detalje. Zadaci iz budućih smena se ne računaju.
  - **„Odsustvo" / „Izostanak"** i **„Pauza"** prikazuju se prema prisustvu. Kod posebnog radnog vremena možete videti „Pauza, vraća se u 14:00", na primer za pauzu za ručak. Tada se osoba ne računa u broj ljudi na smeni, ali je ipak možete izabrati i dodeliti joj zadatak.
  - Radnik kome radno vreme prelazi u sledeću smenu (na primer, u prvoj smeni radi 7–12, 14–17) prikazuje se i na kartici sledeće smene (druge), uz oznaku „do 17:00". Računa se da radi u drugoj i može da dobije zadatak. Posle 17:00 više se ne računa.
  - Označite ljude i izaberite „Dodaj zadatak izabranima (N)" ili „Zakaži prekovremeni".
  - Pored imena dodirnite „Zašto?" da vidite zašto osoba danas radi tu smenu (vidi 9.6).
- **„Primopredaja".** Prikazuju se „Predato od prethodne smene", „Zadaci smene" i „Završeno u ovoj smeni". Obično vidite svoju ekipu, a administratori ekipu koja sada radi. Ako gledate smenu koja nije trenutna (na primer, vaša ekipa je slobodna i vidite njenu sledeću smenu), pored „Primopredaja" stoji oznaka, na primer „Prikaz: Smena 1 Treća smena 11-25 · sledeća smena". Tada „Završeno u ovoj smeni" prikazuje poslednju smenu koju je ekipa odradila, a prvi red liste kaže koji je to dan i smena.
- **„Današnji raspored"** je ispod kartica smena. U početku je skupljen. Sistem pamti da li ste ga ostavili otvorenog. Tu vidite koju smenu danas radi svaka ekipa. **Dodirnite ekipu da ispod vidite njenu primopredaju.** Kad završite, dodirnite „Nazad na trenutnu".

### 6.2 Novi zadatak
Otvorite „Zadaci" ili početnu stranu → „Novi zadatak".
- **„Opis posla".** Pišite na bilo kom od tri jezika. Ostala dva prevoda pojavljuju se nekoliko sekundi posle čuvanja.
- **„Vrsta".** Izaberite „Kvar" / „Planirano održavanje" / „Obilazak" / „Ostalo". Podrazumevano je „Ostalo". Zadaci iz periodičnih obilazaka automatski dobijaju „Obilazak". Statistika opreme se vodi po vrsti zadatka. **Kad popravljate pokvarenu opremu, izaberite „Kvar".** Na kartici zadatka označene su popravke kvarova i plansko održavanje.
- **„Oprema"** (neobavezno, može više) povezuje zadatak sa opremom iz spiska, na primer kad se u jednom obilasku pregleda više mašina. Ispod se tada pojavljuje **„Rezultat provere"**, poseban blok za svaku opremu:
  - Kliknite „Ispravno", „Problem otklonjen" ili „Problem nije otklonjen"; ponovni klik na isto dugme poništava izbor. Kod više opreme kliknite „✓ Sve ispravno" (svi koji još nisu popunjeni postaju „Ispravno"), pa izmenite onu sa problemom.
  - Za opremu sa problemom (i za zadatke „Kvar" i „Planirano održavanje") možete izabrati „Deo" te opreme; za opremu sa problemom i za zadatke „Kvar" i „Kategorija kvara".
  - Možete popuniti i kasnije, u detaljima zadatka (vidi dole).
  - Ako pogon ima „Podrazumevana kategorija kvara" (na primer elektro pogon: „Električni"), kad označite problem ili dodate opremu zadatku „Kvar", „Kategorija kvara" je unapred izabrana; promenite je ako nije tačna.
- **„Vođa ekipe" i „Učesnici".** Možete izabrati sve ljude na ovoj smeni u pogonu, bez obzira na ekipu. Tu su i oni koji su „Pauza" za ručak i oni kojima radno vreme prelazi u ovu smenu. Na primer, radnici dnevne ekipe sa radnim vremenom 06:00-18:00 mogu se birati u drugoj smeni od 15:00-18:00. Ako je neko na odsustvu, slobodan ili radi drugu smenu, prvo ga rasporedite u ovu smenu u „Prisustvo". Administratori sistema i pogona mogu da biraju radnike u okviru svojih prava.
- **Predlog ljudi.** Ispod „Učesnici” kliknite „Predlog ljudi ▾”. Lista prikazuje ljude koje možete rasporediti u ovoj smeni, poređane po zapisima iz poslednje godine: koliko puta su radili na ovoj opremi / delu, prosečno vreme, slični poslovi, ista vrsta zadatka i da li su sada „Zauzet / Raspoređen / Slobodan”. Klik na ime dodaje osobu u zadatak (ako nema vođe ekipe, postaje vođa). To je samo predlog iz zapisa u sistemu; što više zapisa, to tačnije.
- **Ko može da napravi zadatak.** Šef smene glavne ekipe i svi koji rade u toj smeni i imaju pravo „Novi zadatak".
- **„Status".** Za naknadni unos možete odmah postaviti „U toku" ili „Završeno".
- Po potrebi popunite „Početak", „Završetak", „Preostali problemi" i dodajte „Slike". „Završetak" ne može biti posle sadašnjeg trenutka.
- **„Smena zadatka".** Obrazac prikazuje datum i smenu u koju se zadatak upisuje. Proverite pre čuvanja.
  - Kad je za ekipu izabrano **„Automatski"** (podrazumevano; pored piše predložena ekipa), odlučuje vaše prisustvo tog dana:
    - Sada radite: trenutna smena. Ako vaša ekipa ne radi tu smenu (na primer, radnik dnevne ekipe sa radnim vremenom 06:00-18:00 u 16:00, kad je već druga smena), zadatak ide u primopredaju glavne ekipe druge smene.
    - Došli ste ranije, a vaša smena još nije počela (na primer, radite od 06:30, a zadatak unosite na sastanku u 06:45): vaša smena (prva).
    - Danas menjate nekoga u drugoj ekipi: ekipa u kojoj radite zamenu, i do 2 sata posle te smene.
    - Do 2 sata posle završetka smene: smena koja se upravo završila. Kasnije: sledeća smena vaše ekipe.
  - **Ako izaberete ekipu, zadatak ide toj ekipi.** Izbor ekipe imaju samo administratori sistema i pogona; za ostale je uvek automatski.
  - Ako ta ekipa sada ne radi, izaberite **„naknadno"** (smena koja se završila, najviše 12 sati unazad) ili **„sledeća"**; uz obe piše datum. Na primer, u 17:30 izaberite „naknadno" da upišete posao iz današnje prve smene.
  - Ako je status „U toku" ili „Završeno", a smena još nije počela, žuta napomena vas podseća da proverite smenu.
  - Ako pri čuvanju piše da smena više ne može da se izabere, smena se promenila dok je obrazac bio otvoren. Proverite novu smenu i sačuvajte ponovo.
  - Ako posao mora da se radi u određenoj smeni (na primer, prvoj), upotrebite rezervaciju ispod i upišite planirani početak u toj smeni.

**Planiranje posla unapred** (na primer, održavanje uz isključenje struje sutra u 08:00)

1. Uključite „Zakazano (u primopredaji od zakazanog vremena)". Unesite „Planirani početak" (u narednih 60 dana) i „Prikaži ranije (min)". Ako unesete 30 minuta, zadatak ulazi u listu za rad u 07:30.
2. Pod „Ko preuzima" izaberite „Fiksna ekipa" i proverite prikaz smene. Zadatak ide u smenu u kojoj je planiran početak. Ako ekipa tada radi tu smenu, zadatak pripada toj smeni. Ako ekipa ne radi tu smenu, ali ste vi ili ekipa još na poslu (na primer, radnik dnevne ekipe rezerviše sebi posao u drugoj smeni u 16:00), zadatak ide glavnoj ekipi te smene. Ako je ekipa slobodna, ide u njenu sledeću smenu. Šefovi smena, radnici koji u toj smeni mogu da prave zadatke i administratori pogona mogu da izaberu i „Glavna ekipa koja tada radi". Vođa te smene će rasporediti ljude. Ako pregled prikaže „Tada nema glavne ekipe na dužnosti. Izaberite fiksnu ekipu.", izaberite „Fiksna ekipa".
3. Posle čuvanja u primopredaji odgovarajuće ekipe otvorite „Uskoro zakazano (N)". U vreme prikaza rezervacija automatski ulazi u „Zadaci smene". Ako do planiranog početka niko ne započne rad, zadatak se označava crveno i ide na vrh. Kartica sledeće smene pokazuje koliko rezervacija te smene još nije ušlo u listu za rad.
4. Ako običan zadatak nije započet ni predat, otvorite detalje i izaberite „Izmeni" da promenite rezervaciju. Isključite rezervaciju da zadatak ponovo bude običan. Za otkazivanje celog zadatka izaberite „Odbaci".

### 6.3 Izmena zadataka i ispravka prevoda
- U detaljima zadatka izaberite „Izmeni" da promenite sadržaj, ljude, vreme ili preostale probleme.
- Ako promenite original, sistem nudi „Prevedi ponovo" i „Zadrži prevod".
- Ako prevod nije tačan, izaberite „Ispravi prevod" i ispravite ga ručno. Takav prevod dobija oznaku „Ručno ispravljeno". Automatski prevod ga više neće prepisati.

### 6.4 Predaja posla sledećoj smeni
Jedan posao čini jedan niz predaja, a svaka smena radi jedan deo. Ako posao nije završen u vašoj smeni:

1. U detaljima zadatka, pod „Dnevnik smene”, kliknite na „Dodaj zapis” i zabeležite dokle ste stigli i na šta sledeća smena treba da obrati pažnju.
2. U detaljima zadatka kliknite na „Predaj” ili označite više zadataka pod „Primopredaja” na početnoj strani i kliknite na „Predaj izabrano”.
3. Potvrdite predloženu ekipu ili izaberite drugu. Opcija „Svoja ekipa (sledeća smena)” predaje posao sledećoj smeni vaše ekipe. Za predaju drugom pogonu izaberite ekipu pod „Drugi pogoni”.
4. Za zadatak u toku prikazuje se „Kraj ove etape”. Podrazumevano je to trenutno vreme ili kraj smene ako je smena već završena. Vreme možete promeniti: najranije na početak, najkasnije na sadašnje vreme (ako ste ostali prekovremeno, pomerite ga kasnije). Ako izaberete „Svoja ekipa (sledeća smena)”, nova etapa se u primopredaji pojavljuje tek u sledećoj smeni vaše ekipe. Po želji unesite „Napomena za primopredaju”, koja će se prikazati kao preostali problem na novom zadatku.
5. Etapa vaše smene dobija status „Predato”. Sledeća smena dobija novu etapu sa statusom „Nije započeto”, vidi sadržaj, prevode, slike i dnevnik smene, raspoređuje ljude i klikne na „Započni” kada počne rad. Rad koji je prethodna smena već započela stiže sa statusom „U toku”, a prvo dugme je „Nastavi rad”: kada preuzmete posao, kliknite ga i izaberite početak svoje etape (podrazumevano sada); ako odmah kliknete „Završi”, početak birate u prozoru za završetak. U detaljima zadatka, pod „Etape rada”, prikazani su smena, ljudi, status i sati rada za svaku etapu, kao i ukupni sati.
6. **Izmena etape**: u „Etape rada” dodirnite „Izmeni” pored etape da promenite početak / kraj, vođu ekipe i učesnike. Predate i završene etape može da menja samo ko sme da menja završene zadatke (podrazumevano administrator); etapa u toku se menja kao i obično.
7. **Vreme po osobi**: svako se podrazumevano računa od početka do kraja etape. Ako je neko odlazio (npr. na ručak, radio pre i posle podne), u „Izmeni” u njegovom redu dodirnite „Posebno vreme” i upišite periode kada je radio (najviše 4, unutar etape). Ko još radi, kraj poslednjeg perioda može ostati prazan (= do kraja etape). „Cela etapa” vraća podrazumevano. U etapama se vide sati svake osobe i „Ukupno ljudi”.
8. **Posao od više dana („Danas do ovde" / „Nastavi rad")**: posao se ne predaje drugoj smeni, nego se isti posao sledećeg dana nastavlja sa drugim ljudima (npr. podizanje koje sme samo prva smena). Na kraju dana u detaljima zadatka izaberite „Danas do ovde" i unesite današnji završetak (podrazumevano sada); zadatak ostaje „U toku", na kartici piše „⏸ Danas do ovde 14:50", a ti radnici se više ne računaju kao zauzeti. Ako se istog dana vratite na posao, u „Još ▾" izaberite „Nastavi danas". Sledećeg dana na istom zadatku izaberite „Nastavi rad" (prvo dugme u detaljima je uvek „sledeći korak": „Započni" kod nezapočetog, „Danas do ovde" kod zadatka u toku danas, „Nastavi rad" kod pauziranog ili jučerašnjeg; drugo dugme je uvek „Završi"): potvrdite završetak prethodnog puta (podrazumevano vreme pauze, a ako pauza nije upisana, kraj te smene; može se promeniti). Sistem otvara novi „2. put" i formu za izmenu: prvo izaberite vođu ekipe i učesnike, a „Započni" kad počne rad. I druga ekipa može da nastavi; novi put pripada njenoj ekipi. Prethodni putevi su označeni „Nastavljeno", a u „Etape rada" vide se svi putevi, sati po osobi i ukupno. „Nastavi rad" se ne računa kao predaja. Redovan posao koristi vreme prvog unosa, a posao sa planiranim trajanjem ili remontom svoj planirani rok. Podzadatak projekta ili obilaska koji se može predati i posle „Danas do ovde" se 30 minuta po završetku smene automatski predaje ekipi na smeni (taj put se završava u vreme pauze); da ostane vašoj ekipi, isključite predaju. Ova dva dugmeta rade samo uz mrežu.

- Crveno upozorenje prikazuje koliko puta je zadatak predat („Nastavi rad" se ne računa). Za velike poslove od više dana koji se dele na više delova možete koristiti i „Projekti”.

- **Zadaci koji se ne predaju.** Kad pravite ili menjate zadatak, isključite „Može se predati" da ostane vašoj ekipi. Tada nema dugmeta „Predaj". U primopredaji na početnoj strani kvadratić za izbor je siv i ne može da se označi. Na kartici piše „🔒 bez predaje". Takav zadatak se ni automatski ne predaje. Podprojekti prate podešavanje projekta. Ako ostane nezavršen za neku kasniju smenu, na kartici piše trenutna smena vaše ekipe (ili sledeća, kad niste na poslu), a u detaljima zadatka i prvobitna smena. Birate ljude koji su na toj smeni. Kad pritisnete „Započni" (ili odmah „Završi"), zadatak se vodi pod smenom u kojoj je stvarno započet, i u izvozu i u statistici. Ako to uradite posle smene, vodi se pod poslednjom smenom koju je vaša ekipa radila. Prvobitna smena ostaje u istoriji izmena.

### 6.5 Odbacivanje zadatka
Za zadatak koji više ne treba raditi u detaljima zadatka u „Još ▾" izaberite „Odbaci". **Obavezno unesite razlog.** Posle odbacivanja zadatak se ne može menjati.

### 6.6 Šta još može šef smene
- Prisustvo: upisuje odsustva, menja smene, grupno raspoređuje ljude i upisuje prekovremeni rad za svoju ekipu (vidi odeljak 8).
- Raspored: koristi „Promena smene ekipe" za svoju ekipu ili je menja sa drugom ekipom (vidi odeljak 9).
- Projekti i periodični obilasci: pravi ih za svoju ekipu (vidi odeljak 7).
- Oprema: dodaje ili menja opremu.
- Spisak radnika: **resetuje lične lozinke** članovima svoje ekipe koji koriste lični nalog. Ako mu je to pravo dodeljeno, vidi i rezultate testova svoje ekipe.
- Izvoz u Excel: izvozi zadatke i prisustvo svoje ekipe.

## 7. Projekti i periodični obilasci

Obe kartice su na strani „Projekti". Kartica „Plan remonta" sadrži termine mesečnog remonta i listu poslova koji čekaju remont.

| | „Projekti" | „Periodični obilasci" |
|---|---|---|
| Namena | Veći jednokratni posao u više koraka, na primer „Remont kugličnog mlina 1#" | Redovan posao u utvrđenim razmacima, na primer „Ponedeljkom proveriti valjke transportne trake" |
| Kada nastaju zadaci | Odmah po kreiranju projekta | Automatski kada dođe vreme |
| Kada je posao završen | Kada su svi podprojekti završeni ili odbačeni | Svaka dodela se završava posebno. Obilazak ostaje aktivan. |

### 7.1 Projekti
1. Otvorite „Projekti" → „Novi projekat". Unesite „Naziv projekta" na bilo kom od tri jezika (prevodi se automatski), postavite „Rok" i podesite „Može se predati". Kad je predaja isključena, projekat ima oznaku „bez predaje".
2. Dodajte podprojekte i izaberite kome ide svaki:
   - **„Ekipi".** Šef smene zatim raspoređuje ljude.
   - **„Osobi".** Ta osoba vodi zadatak. Zadatak ide njenoj ekipi od prve sledeće smene koju ta osoba radi. Pri izboru piše kada ko radi sledeću smenu.
3. Podprojekti su obični zadaci u primopredaji odgovarajuće ekipe. Na kartici piše „📁 Naziv projekta Završeno/Ukupno".
4. Ako je osoba slobodna ili odsutna, izaberite „Dodeli drugačije" da pošaljete podprojekat drugoj osobi ili ekipi.
5. Ako se projekat može predavati, nezavršeni podprojekti se automatski predaju ekipi na smeni 30 minuta po završetku smene. Ako je predaja isključena, ostaju prvobitnoj ekipi i ne mogu se predati ni ručno.
   - **Pregled na primopredaji.** Od 15 minuta pre kraja smene (06:45, 14:45, 22:45) smena koja preuzima na početnoj strani vidi te poslove u delu „Za preuzimanje". Tada je moguć samo pregled, a prethodna smena radi kao i do sada.
   - **Početak rada posle promene smene.** Od 07:00, 15:00 ili 23:00 otvorite stavku i izaberite „Preuzmi i započni". Posao prelazi vašoj smeni i počinje da se meri vreme; zatim izaberite radnike. Potrebna je mreža.
   - **Automatska predaja.** Ako niko ne preuzme, 30 minuta posle kraja smene posao se automatski predaje i pojavljuje u „Predato od prethodne smene".
   - Ako je prethodna smena zaboravila da izabere „Završi", može to da uradi dok posao ne bude preuzet, ali više ne može da izabere „Započni". Posle preuzimanja o poslu odlučuje nova smena.
   - Više stavki istog projekta prikazano je u jednom redu (📁 naziv projekta i napredak); dodirnite ga da ga otvorite.
6. Kada su svi podprojekti „Završeno" ili „Odbačeno", projekat se automatski zatvara. Dodavanje novog podprojekta ga ponovo otvara.
7. **„Planirani početak".** Pri kreiranju postavite vreme početka (na primer, sledeći ponedeljak u 08:00) i „Prikaži ranije" (podrazumevano 30 minuta). Do vremena prikaza podprojekti se ne pojavljuju na listi za rad u primopredaji i zbog njih radnici nisu označeni kao zauzeti. Na strani projekta i kartici zadatka piše „⏰ Počinje 12-01 08:00". Podprojekti pripadaju smeni u kojoj počinju. Ako promenite vreme početka u detaljima projekta, ono se menja i za nezapočete podprojekte. Ako ga ne postavite, pojavljuju se odmah.
8. Dodirom na „📁 Naziv projekta" na zadatku otvara se projekat.

Šefovi smena mogu da dodele podprojekte samo svojoj ekipi i ekipama koje se s njom prikazuju. Administratori mogu da biraju bilo koju ekipu.

### 7.2 Periodični obilasci
U izmeni obilaska možete direktno uneti „Stalne kontrolne stavke (opciono)”. Kopiraju se pri svakoj dodeli, pa ne morate ponovo da ih dodajete u projekat. Izmene važe samo za buduće dodele. Opcija „Smena sama dodaje stavke” takođe može da ima stalne stavke; za promenljive poslove kao LOTOTO ostavite ih prazne i unosite stvarni rad tokom smene.

1. Otvorite „Projekti" → karticu „Periodični obilasci" → „Novi obilazak".
2. Upišite šta treba uraditi i izaberite **„Učestalost"**:
   - Svakog dana ili svakih N dana.
   - Jedan ili više dana u nedelji.
   - Tri puta mesečno: 1, 11. i 21. dana u izabrano vreme. To nije razmak od 10 dana.
   - Jedan ili više dana u mesecu. Za 29–31. u kraćem mesecu koristi se poslednji dan.
   - Jedan ili više datuma u godini. Može da se ponavlja svakih N godina.
   - „Po smenama" (prva / druga / treća, na svakih N smena).
3. Podesite **„Kome"**:
   - „Ekipi koja je tada na smeni".
   - Ili „Određenoj ekipi". Ako je ekipa tada slobodna, obilazak se pomera u njenu sledeću smenu. Možete unapred izabrati učesnike.
4. Dok menjate obilazak, proverite pregled „Sledećih 5 puta" ispod da potvrdite termine.
5. Možete dodati **„Stavke"**. Svaki put kad dođe termin, sistem pravi projekat, a svaka stavka postaje podprojekat. Za svaku možete posebno izabrati ekipu ili osobu. Ovo odgovara poslu kao što je mesečni pregled opreme u 5 stavki.
   - **Za posao bez fiksnog broja stavki (na primer, isključenje i uključenje struje):** uključite „Smena sama dodaje stavke", izaberite „Po smenama" i podesite na svaku 1 smenu. Na početku smene u listi „Zadaci smene" u primopredaji pojavljuje se folder 📁 Isključenje i uključenje struje · „Završeno 0/0, ostalo 0". Desno dodirnite „+ Dodaj stavku" pri svakom isključenju ili uključenju i napišite šta ste uradili. Dodirnite levu stranu foldera da vidite detalje projekta i sve stavke dodate u smeni. Otvorite stavku da počnete ili završite posao, upišete ljude ili napišete belešku kao na običnom zadatku. Stavke u listi za rad ostaju u folderu. Kad sve završite, folder prelazi u „Završeno u ovoj smeni". Ako na kraju smene nema nijedne stavke, automatski se zatvara kao „Ništa u smeni". Nezavršeni poslovi prelaze sledećoj smeni ako je predaja uključena. Stavke mogu da dodaju vođa i radnici koji mogu da prave zadatke u toj smeni.
   - **„Od datuma".** Za svaki raspored možete izabrati početni datum. Pre tog datuma ništa se ne dodeljuje.
6. Izaberite „Pošalji sada" za jednu trenutnu dodelu. U istoriji dodela piše ko je primio svaku. Ako ima stavki, izaberite „Projekat".
7. Obilazak koji je već dodeljivan ne može se obrisati. Kad više nije potreban, isključite „Aktivno".

Šefovi smena mogu da upravljaju samo obilascima koji su stalno dodeljeni njihovoj ekipi. Ostale mogu da pregledaju.
- **Opcija „Može se predati".** Kad je isključite, zadaci koje obilazak napravi (ili projekti ako ima stavki) ostaju ekipi kojoj su dodeljeni. Ne mogu se predati. Na listi obilazaka ispod naziva stoji „bez predaje".
- **Plan završetka.** Za velike obilaske koji ne mogu da se završe u jednoj smeni (npr. pregled svih kablovskih kanala) izaberite „Predviđeno trajanje" i unesite broj dana. Svaki dodeljeni zadatak (ili projekat sa svim stavkama, ako ih ima) računa dan dodele kao prvi dan. Do roka nema upozorenja o kašnjenju na početnoj strani; crveno je tek ako nije završen do roka. Podrazumevano je „Redovan posao", sa starim pravilima. Promena važi samo za buduće dodele; već dodeljeni ostaju isti (njih menjate na samom zadatku ili projektu, „Plan završetka"). U spisku obilazaka takav obilazak ima oznaku „rok N dana".
- **Prikaži ranije.** Ako želite da smena koja preuzima vidi zadatak već na primopredaji (06:45, 14:45, 22:45), za „Vreme" stavite početak te smene (npr. 07:00), a u „Prikaži ranije" 30 min: zadatak se šalje u 06:30, odmah se pojavljuje u „Zadaci smene" prve smene i pripada njoj, a ne noćnoj smeni koja se još nije završila (ranije bi u 07:30 automatski bio predat dalje). U pregledu ispod svakog puta piše „u listi od 06:30", a u spisku oznaka „30 min ranije". Podrazumevano je 0 = šalje se tačno u zadato vreme.

### 7.3 Dugotrajni poslovi i poslovi koji čekaju mesečni remont

Pri dodavanju ili izmeni zadatka ili projekta izaberite „Plan završetka":

- **Redovan posao:** ostaju postojeća pravila za prekoračenje roka.
- **Predviđeno trajanje:** unesite broj kalendarskih dana, na primer 30 ili 60. Dan postavljanja plana je prvi dan; kod budućeg zadatka ili projekta računa se od planiranog početka. Do kraja roka nema upozorenja zbog broja sati ili predaja. Posao ostaje među redovnim obavezama svoje ekipe, bez posebnog plana rada na početnoj strani. Obična izmena, predaja i nastavak ne pokreću rok iznova. Promena broja dana zadržava prvobitni početak.
- **Čeka mesečni remont:** posao možete upisati pre nego što je termin poznat. Ostaje na listi zadataka i listi čekanja za remont, ali se još ne pojavljuje među tekućim obavezama, ne računa ljude kao zauzete i nema upozorenja o prekoračenju.

Kada se termin potvrdi, administrator pogona ili osoba sa pravom „Plan remonta (termini)” otvara „Projekti" → „Plan remonta" → „Dodaj termin remonta" i unosi početak i završetak, sa satima i minutima. Koristi se lokalno vreme fabrike. Na primer, od 10. januara u 08:30 do 11. januara u 18:00. Od početnog trenutka posao ulazi u redovne obaveze odgovarajuće ekipe. Ako nije završen do krajnjeg trenutka, tada prekoračuje rok. Postojeći poslovi automatski se povezuju sa terminom, bez dupliranja; možete prvo uneti posao ili termin.

Ostaje samo mesečni remont. Postojeći godišnji remonti i poslovi prelaze u mesečne, uz očuvane zapise i veze. Raniji termini uneti samo datumom zadržavaju svoje vremenske granice i mogu se izmeniti do minuta.

Podprojekti koriste zajednički plan projekta. Trajanje menjajte u projektu. Sistem sprečava pomeranje ili brisanje termina ako bi se time sakrio već započet posao.

Za rad samo u stalnoj dnevnoj smeni isključite predaju, na kraju dana izaberite „Danas do ovde", a sledeći put „Nastavi rad". Za rad u više smena ostavite predaju uključenu. U oba slučaja ostaje isti rok.

## 8. Prisustvo, promene smena i prekovremeni rad

Na strani „Prisustvo" je tabela sa jednim redom po osobi i jednim poljem po danu. Prikazuje smenu (prva / druga / treća / slobodno), odsustvo i druga stanja.

- **Podrazumeva se da svi rade po rasporedu.** Upisuju se samo izuzeci.
- Dodirnite polje da izaberete „Prisutan" (izaberite „Stvarna smena"), „Odsustvo", „Bolovanje", „Izostanak" ili „Slobodan". Možete i izabrati „Vrati na raspored". U polju možete videti i **na kojim zadacima je osoba radila tog dana**.
- **Ako izaberete ekipu za zamenu i ostavite smenu praznu, osoba prati raspored te ekipe.** Radi njene smene i odmara kada i ona. Na primer, pod „Grupno raspoređivanje" postavite da radnik nekoliko nedelja menja ekipu 4 i ostavite smenu praznu. Ako izaberete smenu, važi izabrana smena.
- Kada upisujete prisustvo radniku na njegov slobodan dan bez zamene druge ekipe, morate izabrati smenu. U suprotnom sistem prikazuje „Ime tog dana ne radi; izaberite smenu" (sa imenom radnika) i ne čuva unos.
- Dodirnite „Zašto?" gore desno u prozoru polja da vidite kako je dobijen rezultat (vidi 9.6).
- **„Grupno raspoređivanje".** Podesite prisustvo za više ljudi tokom više uzastopnih dana. Na primer, da nekoliko ljudi za vikend pokrije treću smenu ekipe 2, izaberite ljude i datume, zatim „Prisutan" i ekipu 2 pod „Za koju ekipu".
- **Zamena smena između dve osobe.** Pomoću „Zameni smenu tog dana sa" i „Zameni" zamenite im smene za jedan dan. Mogu da budu iz različitih ekipa ili jedna osoba može da bude slobodna, ali samo u istom pogonu; za pomoć iz drugog pogona koristite „Grupno raspoređivanje".
- Radnik koji pomaže drugoj ekipi u njenoj tabeli ima oznaku „Pomoć".
- **„Zakaži prekovremeni".** Odredite do kada traje prekovremeni rad posle smene za izabrane osobe ili celu ekipu. Na početnoj strani u pregledu radnika piše „prekovremeno do HH:mm". U tabeli prisustva i izvozu vide se sati prekovremenog rada.
- Oznaka ⏱ u polju znači posebno radno vreme (na primer, 7–12, 14–17). Zadržite pokazivač na polju da vidite tačne sate.
- **Mesečna tabela prisustva** (administratori). Format je isti kao kod fabričke kadrovske službe (Year / Month, datumi i dani u nedelji, ime u koloni A, Sap No. u koloni B, jedan red po osobi, jedno polje po danu, grupisano po ekipama).
  - **„Preuzmi mesečnu tabelu".** Prvo izaberite mesec gore levo. Preuzeta tabela već sadrži prisustvo svake osobe za svaki dan prema rasporedu i unetim izmenama. Promenite samo polja sa odsustvom, promenom smene ili drugim izuzetkom, pa uvezite tabelu.
  - Prisustvo u „Izvoz u Excel" ima isti format, sa jednim listom za svaki mesec.
- **„Uvezi prisustvo"** (administratori). Direktno uvezite **fabričku mesečnu tabelu prisustva** (jedna osoba po redu i jedan dan po koloni).
  - Ako tabela ima godinu i mesec (Year / Month) ili datume, sistem koristi njih. Za starije tabele bez godine ili meseca koristi mesec izabran gore levo i redosled kolona, čak i ako su brojevi dana u zaglavlju pogrešni. Sistem proverava dane u nedelji prema tabeli. Ako se ne poklapaju, izabran je pogrešan mesec.
  - Sap No. se poredi sa brojem radnika u spisku. Ako nedostaje, koristi se ime. Za osobe sa istim imenom potreban je Sap No.
  - Unosi kao `1-8h`, `1-10h` i `1-12h` čitaju se samo kao smena (1 = prva smena). Broj sati se ne uzima u obzir.
  - Prvo upišite **broj radnika** u spisak (= Sap No. u tabeli).
  - `1 / 2 / 3` = prva / druga / treća smena (**treća smena se vodi na dan kada se završi**, kao u tabeli), `/` = slobodno. AL, UL, BT i razne oznake PL… = odsustvo, SL, SLI, SLP = bolovanje, PH, RH, SH = slobodno, EH = prisustvo, RW = izostanak. Oznake kao AL i SL prikazuju se u poljima kako su upisane.
  - Polja koja se poklapaju sa rasporedom se ne upisuju. Razlike (odsustvo, zamena ekipe, promena smene i slično) čuvaju se kao izmene. Prazna polja ništa ne menjaju. Ako istu tabelu uvezete dva puta, rezultat je isti.
  - Ako sistem ne prepozna neko polje (na primer, zbog greške u pisanju) ili nema broj radnika u spisku, cela datoteka se odbija. Sistem javlja red, broj radnika i dan. Ispravite tabelu pa je uvezite ponovo.
  - I dalje možete da uvezete stari obrazac (datum, broj radnika, ime, stanje, smena i napomena, po jedan unos u redu).

Šef smene može da menja prisustvo svojoj ekipi i da rasporedi ljude iz drugih ekipa da rade sa njegovom. Administrator može da menja prisustvo svima. Sve izmene ostaju zabeležene.

## 9. Raspored

> **Treća smena se vodi na dan kada se završi**, kao u fabričkoj tabeli prisustva. Od 11-21 23:00 do 11-22 07:00 računa se kao treća smena za **11-22**. Zato je dnevni redosled treća → prva → druga smena.
> Posle 23:00, „Trenutno na smeni" na početnoj strani već prikazuje datum sledećeg dana. Isto pravilo važi za kalendar, prisustvo, izvoz i statistiku.

### Kako promeniti raspored? (Četiri načina)
Na vrhu „Raspored" i „Prisustvo" otvorite „Kako promeniti raspored?" da vidite četiri načina promene. Dodirnite „Otvori" da otvorite odgovarajuće mesto.

| | Dugoročno (važi ubuduće) | Za određene dane (važi samo tih dana) |
|---|---|---|
| **Ekipa** | Ciklus ekipe: „Raspored" → „Podešavanja" → „Ekipe" | Promena smene cele ekipe ili zamena dve ekipe: „Raspored" → „Promena smene ekipe" |
| **Osoba** | Promena ekipe ili lični ciklus: „Radnici" → „Dugoročni raspored" | Odsustvo, zamena ekipe, promena smene, grupni raspored ili zamena dve osobe: „Prisustvo" |

**Šta ima prednost:** osoba određenog dana > dugoročni raspored osobe > ekipa određenog dana > dugoročni raspored ekipe. Na primer, ako je dnevna ekipa prebačena na slobodan dan, ljudi sa ličnim ciklusom i dalje rade po svom rasporedu. Ako nekome promenite prisustvo, važi taj unos.

U „Ljudi i raspored" → „Raspored":

### 9.1 Kalendar smena
Prikazuje koju smenu svaka ekipa radi svakog dana. Gore su upozorenja za mesec, na primer kada u nekoj smeni nema ekipe ili dve glavne ekipe rade istovremeno.

- Sitni tekst ispod polja:
  - „bilo: Druga smena" znači da je smena promenjena.
  - „7-12 14-17" znači da je upisano posebno radno vreme.
  - „po radnicima" znači da je ekipa slobodna, ali da su neki članovi pojedinačno raspoređeni pa se računa da ekipa radi tu smenu. **Ako ekipa tog dana ima „Promena smene ekipe", ta promena ima prednost.** Ako je ekipa podešena na slobodno, ostaje slobodna. Pojedinačno raspoređeni radnici rade i prikazuju se sa glavnom ekipom te smene.
- Ako imate pravo da menjate smene, dodirnite polje da otvorite „Promena smene ekipe". Pri vrhu prozora možete da otvorite „Zašto?". Ako nemate pravo, dodirom se odmah otvara objašnjenje (vidi 9.6).

### 9.2 Promena smene ekipe (privremeno)
- **Prebacite celu ekipu u drugu smenu određenih dana.** Izaberite prvu / drugu / treću smenu / slobodno ili „⏱ Tačno vreme" (na primer, 07:00–12:00, 14:00–17:00).
  - Radno vreme se svuda unosi isto (prisustvo, promena smene ekipe, ciklus smena), u minut. Na računaru izaberite pun sat ili pola sata sa liste, ili upišite `0715` ili `7:15`. Na telefonu koristite njegov birač vremena. Crveno polje znači da vreme nije prepoznato: ispravite ga pre čuvanja.
  - Vreme koje često koristite sačuvajte pomoću „Sačuvaj kao obrazac", pa ga birajte u „Moji obrasci radnog vremena". Za izmenu izaberite obrazac, promenite vreme, sačuvajte ga pod istim nazivom i potvrdite. Obrasce vidite samo vi. Izmena ne utiče na već podešene smene.
- **Zamenite dve ekipe** za određene dane. Ponovite zamenu da ih vratite.
- Izaberite „Vrati po rasporedu" da poništite promenu.
- Kliknite na „Pregled izmene” da uporedite ekipe, broj radnika, ispomoć drugih pogona i vidljive automatske rezervacije. Otvorite „Lični izuzeci i razlozi” za lične cikluse i prisustvo. Upozorenja su nova, postojeća ili rešena. Manji broj radnika je upozorenje bez fiksnog minimuma.
- Proverite datume, datum smene i primopredaju. Za 1. april interval 22:00–06:00 počinje 31. marta. Izaberite „Nazad na izmenu” ili „Potvrdi i sačuvaj”. Ako su se podaci promenili, ponovite pregled.
- Šef smene može da menja smenu svoje ekipe. Za zamenu je dovoljno da je jedna od dve ekipe njegova.

### 9.3 Ekipe (administratori)
Nalaze se desno u „Raspored" pod „Podešavanja" → „Ekipe". „← Nazad na raspored" vraća na kalendar.

- **Podesite ciklus za svaku ekipu.** Odredite koliko dana traje, koja se smena radi svakog dana i koji je datum dan 1.
  - Za brzo popunjavanje koristite „Četiri ekipe (8 dana)" (prva, prva, druga, druga, slobodno, treća, treća, slobodno: posle druge smene je jedan slobodan dan, a treća se vodi na dan završetka), „Pon–pet prva smena" ili „Jedan slobodan dan nedeljno".
  - Pomoću ⏱ gore desno u polju dana podesite sate. Možete ih podeliti u više delova (na primer, pre podne 7–12, posle podne 14–17). Deo koji prelazi ponoć (na primer, 22:00–06:00) računa se kao treća smena koja je počela prethodne večeri. Upišite ga prvog.
  - Označite „Praznicima slobodno (radne subote po glavnoj smeni)" da se praznicima ne radi, a da se danima nadoknade radi po rasporedu.
- **„Vrsta".** Izaberite „Po ciklusu" ili „Bez rasporeda (samo po promenama smene)". Ekipe bez stalnog rasporeda obično su slobodne, dok ne promenite smenu ekipe ili pojedinačno ne rasporedite članove.
- **„Glavna ekipa".** Ekipe 1–4 su primer glavnih ekipa koje se na početnoj strani prikazuju odvojeno. Druge ekipe, kao što su dnevna ili privremena, prikazuju se zajedno sa glavnom ekipom iste smene. Šefovi smena obe ekipe mogu da rade sa zadacima druge ekipe.
- **„Privremena ekipa".** Podesite period važenja. Van tog perioda ekipa je slobodna.
- Dovoljan je naziv na jednom jeziku. Sistem ga automatski prevodi.
- Ekipu koja nije korišćena možete da obrišete. Za korišćenu ekipu postavite krajnji datum.

### 9.4 Lični dugoročni raspored
Neki ljudi rade po drugačijem rasporedu od ekipe (na primer, imaju različite slobodne dane). Otvorite „Radnici" → „Dugoročni raspored" za tu osobu. Podesite „Lični ciklus" ili prebacite osobu u drugu ekipu od određenog datuma. Ranije prisustvo ostaje isto. Promene smene ekipe ne utiču na osobe sa ličnim ciklusom.

### 9.5 Vreme smena i praznici (administratori)
I ovo je u „Raspored" pod „Podešavanja".

- „Vreme smena" određuje početke tri smene (podrazumevano 07:00 / 15:00 / 23:00). Treća traje od vremena „Početak treće smene" prethodnog dana do vremena „Početak prve smene" tog dana.
- „Praznici / radne subote (dnevna smena)" važi za ekipe koje ne rade praznicima, kao što je dnevna ekipa.

### 9.6 Zašto? (Kako je određena smena)
Ko vidi „Zašto?" određuje pravo **„Uzrok rasporeda („Zašto?”)"** u meniju „Upravljanje" → „Nalozi i prava" → „Uloge i prava". Izbor je „svoja ekipa" / „svoj pogon" / „cela fabrika" / „ne". Podrazumevano šefovi smena, zamenici i administratori pogona imaju pristup za svoj pogon. Članovi nemaju pristup.

Na smenu neke osobe određenog dana mogu da utiču ciklus ekipe, praznici, promena smene ekipe, lični raspored, promena ekipe i izmene na strani za prisustvo (odsustvo ili zamena ekipe).

Kad je rezultat nejasan, dodirnite „Zašto?". Sistem navodi korake **redosledom kojim važe**, na primer:

1. U spisku radnika: član ekipe „Smena 1"
2. Po rasporedu ekipe „Smena 1"
3. Dan 5 / 8 u ciklusu: treća smena
4. Evidencija prisustva (ručna izmena): prisustvo · zamena za „Smena 4" — Administrator podesio 11-25 14:18, napomena: ekipi 4 nedostaju ljudi
5. Zamena za „Smena 4" bez izabrane smene → druga smena ekipe 4 tog dana
6. Druga smena: „Smena 4" se prikazuje posebno

- **Žuti koraci** menjaju prethodni rezultat (promena smene, odsustvo, zamena ekipe, praznik i slično). Oni obično pokazuju razlog koji tražite. Na svakom piše ko ga je postavio, kada i uz koju napomenu.
- Za izmenu izaberite vezu pored koraka, na primer „Izmeni prisustvo", „Izmeni ovu promenu", „Izmeni dugoročni raspored", „Izmeni raspored ekipe" ili „Izmeni praznike". Otvoriće se prozor za izmenu te osobe, ekipe ili dana. Veze se vide samo ako imate pravo. Za poništavanje upotrebite dugme za vraćanje u tom prozoru („Vrati na raspored" za prisustvo, „Vrati po rasporedu" za promenu smene ekipe).
- Objašnjenje je na tri mesta: u polju prisustva, u polju kalendara smena i pored imena u pregledu radnika na početnoj strani.

## 10. Oprema

Na strani „Oprema" su „Šifra opreme", „Naziv", „Lokacija", „Model / tip" i „Napomena".

- **„Nova oprema".** Šifra opreme mora biti jedinstvena. Naziv, oblast i napomenu unesite na jednom jeziku. Posle čuvanja sistem prevodi na druga dva. Ako promenite prevod, vaša izmena se čuva. Ako promenite original, sistem ponovo prevodi.
- Pri kreiranju ili izmeni zadatka možete izabrati opremu (i više komada). Na kartici piše prva oprema „⚙ Šifra Naziv", a kada ih ima više, iza stoji broj, na primer „+2"; u detaljima zadatka vidi se sva oprema. Zadatak se računa kod svake opreme sa kojom je povezan.
- U koloni „Radnje” otvorite **„Delovi opreme” → „Dodaj deo”**. Unesite naziv na jednom jeziku. Sistem posle čuvanja prevodi prazna polja. Možete upisati i „Model / tip” (čuva se kako je upisan, bez prevoda), „Proizvođač” (zajedno sa modelom služi da se nađe odgovarajući rezervni deo, vidi „Rezervni delovi → Upozorenja”), označiti „Nije potreban rezervni deo” i dodati jednu „Sliku” (na telefonu možete odmah fotografisati); kliknite malu sliku u tabeli da je uvećate, a model se prikazuje i kada birate deo u zadatku. „Izmeni deo” menja naziv, model i sliku. Ispraznite polja koja treba ponovo prevesti. U meniju „⋯” koristite „Pomeri gore” i „Pomeri dole”. Za deo sa zadacima izaberite „Deaktiviraj”, a za nekorišćeni deo „Obriši”.
- **Dokumentacija (crteži, uputstva).** U koloni „Radnje” kliknite **„Dokumentacija”**. Svi mogu da pregledaju na ekranu; za preuzimanje je potrebno pravo „Preuzimanje originalne dokumentacije” (podrazumevano samo administrator sistema), bez njega nema dugmeta „Preuzmi”, a Word i Excel fajlovi se ne mogu otvoriti; za otpremanje je potrebno pravo „Otpremanje dokumentacije opreme”, a za brisanje „Brisanje dokumentacije opreme” (administrator ih dodeljuje u „Upravljanje → Nalozi i prava → Uloge i prava”). Izaberite vrstu (Uputstvo / Crtež / Ostalo), po želji naslov, pa „Otpremi” i fajl (PDF, Word, Excel, tekst, slika, DWG / DXF, ZIP, najviše 200 MB). Tekst iz PDF, Word i tekstualnih fajlova sistem čita („Pretraživo”); slike i skenirani PDF se samo čuvaju („Nije pretraživo”).
- **WinCC tačke.** U koloni „Radnje” kliknite **„WinCC tačke”** da povežete WinCC tačke sa ovom opremom. Potrebni su pravo „WinCC tačke: povezivanje sa opremom” i pravo za izmenu opreme; na početku ih ima samo administrator sistema.
  1. U „Sve tačke” označite tačke. Oznaka „predlog” znači da oznaka ili naziv tačke sadrži šifru opreme; možete kliknuti „Izaberi sve predloge”. **Predlog može biti pogrešan, proverite svaki.**
  2. U „Izabrano” za svaku tačku izaberite namenu (Signal rada / Signal kvara / Ostalo) i deo (nije obavezno). Signal rada: 1 = radi, signal kvara: 1 = kvar; samo za tačke uključeno / isključeno.
  3. Kliknite „Sačuvaj”. Jedna tačka može da pripada većem broju opreme. Oprema sa povezanim tačkama ne može da se obriše dok ih ovde ne uklonite.
- **Snimak kvara**: kad oprema sa povezanim WinCC tačkama ima kvar, sistem za nekoliko minuta sam sačuva krive pre i posle kvara; ništa se ne popunjava. Otvara se u detaljima zadatka, „Snimak kvara”, ili u statistici opreme, na vremenskoj liniji te opreme. Potrebno je pravo „Snimak kvara: pregled” i pristup tom zadatku; na početku ga ima samo administrator sistema.
  1. Svaka tačka ima svoju krivu. **Crvena linija je vreme kvara**, a prekid linije znači da nema podataka. Postavite miš (na telefonu prst) na krivu da vidite vrednost u tom trenutku (za duži period to je prosek, a u zagradi su najmanja i najveća vrednost); na računaru rade i tasteri ← →.
  2. Iznad krivih birate „± 10 min”, „Po sekundi, sve”, „± 1 dan” ili „7 dana pre – 1 dan posle”.
  3. Vreme kvara procenjuje program i može biti netačno. Ko ima pravo, klikne **„Izmeni vreme”** i unese tačno vreme, a podaci se snime ponovo. **Podaci po sekundi čuvaju se samo nekoliko dana, zato izmenite što pre.**
  4. Ako su kasnije povezane nove tačke ili je kolektor naknadno poslao podatke, kliknite **„Snimi ponovo”**. Ono što je već sačuvano ne gubi se.
  **Pretraga dokumentacije**: u prozoru „Dokumentacija” upišite ključnu reč, model ili oznaku i kliknite „Traži” ili pritisnite Enter. Pretražuju se naslov, ime fajla, tekst dokumenta i prevod crteža (PDF, DXF, DWG); više reči odvojite razmakom (sve moraju biti na istoj strani). Rezultat pokazuje broj strane i deo teksta; klik otvara PDF na toj strani, a pronađene reči su označene žutom. I u otvorenom PDF-u postoji polje za pretragu, a „↑” i „↓” vode na prethodnu / sledeću stranu sa rezultatom. Rezultat iz prevoda ima oznaku „English” ili „Srpski”, a klik otvara prevod na tom jeziku. Polje u otvorenom PDF-u pretražuje jezik koji se trenutno gleda. Jezik na koji crtež još nije preveden ne može se pretraživati; dokumenti sa oznakom „Nije pretraživo” (slike, skenovi) nalaze se samo po naslovu i imenu fajla.

  **Pretraga u CAD crtežima**: klik na rezultat za DXF / DWG uvećava to mesto i označava ga žutim okvirom, a „↑” i „↓” vode na prethodno / sledeće mesto. Ako piše „Tekst još nije pročitan, otvorite pregled jednom”, tekst se čita sam kada se prozor „Dokumentacija” otvori na računaru (do 10 MB); za veće fajlove jednom otvorite „Pregled”.
  Dugme „Pregled” otvara PDF, slike i CAD crteže (DXF / DWG) direktno u pregledaču. **Računar**: točkić miša uvećava i umanjuje, a crtež pomerate držeći taster miša. **Telefon**: uvećavate sa dva prsta, pomerate jednim. Možete koristiti i dugmad + i −. „Ceo ekran” prikazuje crtež preko celog ekrana; vraćate se dugmetom „Izađi iz celog ekrana” ili tasterom za nazad.
  PDF: strane su poređane jedna ispod druge; listate prevlačenjem nagore i nadole na telefonu, odnosno točkićem na računaru. Kod PDF-a sa više strana na računaru uvećavate točkićem uz pritisnut taster Ctrl (crtež od jedne strane uvećavate samo točkićem). Možete i strelicama da menjate stranu, unosom broja prelazite na željenu stranu, a dodirom na procenat prilagođavate prikaz širini. CAD crtež: „Uklopi” prikazuje ceo crtež, u „Slojevi” isključujete slojeve koji vam ne trebaju, a padajuća lista menja model i rasporede. CAD crtež se može samo gledati; fontovi i debljine linija mogu se malo razlikovati od CAD programa i merodavan je originalni fajl. Ako je crtež veći od 60 MB ili ne može da se otvori, preuzmite ga i otvorite u CAD programu, ili ga sačuvajte kao DXF / PDF i ponovo otpremite. Kada je prevod uključen, sistem postepeno dopunjava naslove novih i postojećih dokumenata na kineskom, engleskom i srpskom. Naziv i sadržaj datoteke ostaju isti.
  **Prevod crteža**: iznad PDF ili CAD crteža nalaze se dugmad „Original / English / Srpski”. Kada izaberete jezik, kineski tekst se na istom mestu zamenjuje prevodom; originalni fajl se ne menja i uvek možete da se vratite na „Original”. Prvi put sačekajte (crteži sa mnogo teksta traju nekoliko minuta, pregled možete zatvoriti); kasnije se prevod otvara odmah. Za PDF vrste „Crtež” engleska verzija se pravi automatski nekoliko minuta posle otpremanja.
  Ono što već ima prevod ne prevodi se ponovo: tekst pored kog već stoji prevod ostaje isti. Ako je u PDF-u jedna strana na kineskom a druga na stranom jeziku, ili su to dva fajla kod iste opreme, sistem pokazuje gde je ta verzija – kliknite „Otvori”, a ako nije prava, „Ipak prevedi”. Kod CAD fajlova imena smeju da se razlikuju samo po oznaci jezika, npr. „Pumpa CN.dwg” i „Pumpa SR.dwg”.
  Prevod je mašinski: **za povezivanje i parametre merodavan je originalni crtež**. Ako se oznake ili brojevi ne slažu, prevod se ne koristi i ostaje kineski tekst. Skenovi, fotografije, crteži sa tekstom pretvorenim u linije i PDF sa više od 500 strana ne mogu se prevesti. Za stotine strana prevod traje dugo (napredak se vidi iznad); prozor možete zatvoriti i vratiti se kasnije. PDF sa više od 60 strana ne prevodi se automatski posle otpremanja; kliknite na jezik da prevod počne. Ko ima pravo otpremanja može da dopuni rečnik termina i klikne „Prevedi ponovo”.
- Izaberite **„Kopiraj delove sa druge opreme”**, odaberite izvornu opremu i kliknite „Potvrdi”. Sistem dodaje njene aktivne delove koji nedostaju (zajedno sa modelom i slikom).
- **Više dokumenata odjednom.** Pri vrhu strane kliknite **„AI uvoz dokumenata”** i izaberite datoteke ili fasciklu. Sistem predlaže naslov, vrstu i opremu; ništa se ne čuva dok ne proverite i potvrdite. Potrebna su oba prava: „AI uvoz dokumentacije opreme” i „Otpremanje dokumentacije opreme”.
- Na telefonu je svaka oprema na posebnoj kartici, sa dugmadima ispod; izvoz i uvoz su pod „Excel ▾” ako imate oba prava, a sa jednim pravom vidi se samo to dugme.
- **„Rezultat provere"** u detaljima zadatka prikazuje svu opremu ovog zadatka. Ko može da pokrene / završi ili izmeni zadatak, može odmah da klikne „Ispravno", „Problem otklonjen" ili „Problem nije otklonjen" i izabere „Deo" i „Kategorija kvara"; čuva se odmah (potrebna je veza sa serverom). Na kartici zadatka stoji upozorenje „⚠ Neotklonjen problem: N".
- **„AI procena"** uz deo ili kategoriju znači da je sistem pogodio na osnovu opisa posla (posebno za svaku opremu). Kad ih promenite, sistem čuva ručni izbor i više ga ne menja; pri predaji rezultat svake opreme prelazi na sledeći segment.
- Dodirnite **broj zadataka** da vidite zadatke te opreme (otvoreni / svi).
- **„Izvoz u Excel"** (potrebno je pravo „Izvoz opreme i statistike u Excel”, podrazumevano samo administrator sistema). Svaki jezik ima svoju kolonu da kolege iz Srbije mogu da provere unose.
- **„Uvoz iz Excela".** Redovi se povezuju po šifri opreme. Postojeće šifre se ažuriraju, nove se dodaju. Prvo proverite, pa potvrdite. Ako jedan red ima grešku, ništa se ne uvozi.
  - Zaglavlja mogu biti na kineskom, srpskom ili engleskom.
  - Za određeni jezik koristite zaglavlje kao „Naziv sr". Za kolonu bez oznake jezika koristi se trenutni jezik interfejsa.
  - U Excel koloni „Delovi” odvojite nazive znakovima `,`, `，` ili `、`. Izvoz navodi aktivne delove. Uvoz dodaje nedostajuće delove prema jeziku kolone i zadržava postojeće.
- Oprema povezana sa zadacima ne može se obrisati. Ako se više ne koristi, isključite „Aktivna (bez kvačice = neaktivna, ne može se birati u zadacima)". Više se neće nuditi pri kreiranju zadatka.

Administratori, šefovi smena i zamenici podrazumevano mogu da upravljaju opremom. Svi mogu da je pregledaju.

### 10.1 Statistika opreme
Pored naslova strane „Oprema" pređite na **„Statistika"**. Vide je administratori sistema i pogona, šefovi smena i zamenici.
- Izaberite period. Podrazumevano je poslednjih 90 dana. Koristite „Poslednjih 30 dana", „Poslednjih 90 dana" ili „Poslednjih 365 dana".
- Gore su četiri broja za taj period: „Kvarovi", „Oprema sa ponovljenim kvarovima", „Otvoreno" i „Oprema bez zadataka". Zadatak povezan sa više opreme računa se kod svake opreme u tabeli, ali u „Kvarovi" i „Otvoreno" gore samo jednom.
- **Kvarovi se broje po opremi**: oprema u zadatku „Kvar" (osim ako je označena „Ispravno") i oprema kod koje je pri obilasku ili drugom poslu nađen problem („Problem otklonjen" ili „Problem nije otklonjen") računa se po jednom. Ako se u obilasku pregleda 8 mašina i samo jedna ima problem, kvar se upisuje samo njoj.
- **„Oprema sa najviše kvarova"** prikazuje prvih 10. Duža traka znači više kvarova. Obratite pažnju na opremu označenu sa „⚠ Ponavlja se". Imala je najmanje 3 kvara u 30 dana.
- **„Sva oprema".** Za svaku opremu navedeni su „Kvarovi na uređaju", „Neotklonjeni problemi", broj popravki kvarova, planskog održavanja, obilazaka i ostalih zadataka, otvoreni zadaci (i oni koji kasne), prosečno vreme do popravke (od unosa do završetka), sati rada, broj predaja, broj unosa u dnevnik smene i poslednji zadatak. Dodirnite zaglavlje kolone da sortirate.
- **Dodirnite bilo koju opremu** da vidite njene poslove po vremenu. Za svaki piše vrsta, stanje, rezultat provere, deo i kategorija kvara za ovu opremu, koje su smene radile, koliko je trajala popravka i šta je svaka smena zapisala u dnevnik (šta je zamenila ili otkrila). Dodirnite broj da otvorite zadatak.
- „Statistika po delovima” prikazuje „Kvarovi”, „Planirano održavanje”, „Ukupno”, „Otvoreno” i „Ponavlja se”. Deo dobija oznaku ako ima bar 3 kvara u 30 dana. Zadaci bez dela ulaze u „Nerazvrstano”. „Kategorija kvara” prikazuje broj kvarova po kategoriji.
- Posao se računa jednom i kad je predat više puta. Rezultat provere, deo i kategorija kvara uzimaju se iz poslednjeg segmenta.
- **„Izvoz u Excel”** (isto pravo za izvoz) koristi trenutni jezik interfejsa. List „Lanci zadataka” ima kolone „Delovi”, „Kategorija kvara” i „Rezultat provere” (za ovu opremu).

### 10.2 Rezervni delovi

Otvorite „Rezervni delovi" u gornjoj traci ili preko „Još" na telefonu. Postoje tri kartice: „Spisak delova", „Promene zaliha" i „Nepravilnosti". Članovi vide zalihe svog pogona i traže materijal za svoje zadatke. Upravljanje podacima, potvrda izdavanja, popis i Excel zahtevaju odgovarajuća prava; administrator sistema može ovlastiti osobe koje izdaju materijal.

Prvo dodajte deo, pa unesite prijem na lokaciju. Pri dodavanju ili izmeni dela „Naziv" i „Model / specifikacija" imaju crvenu zvezdicu i moraju se popuniti (ako model još ne znate, upišite „待确认", „未知" ili „-": deo se čuva, u spisku i dalje piše „Nedostaje: model" i provera vas podseća; „/" ili „*" se takođe čuvaju, ali ih sistem smatra pravim modelom i više ne podseća). Glavni tehnički podaci, proizvođač i odgovarajuća oprema mogu ostati prazni. Unesite i jedinicu; slika nije obavezna, a prazna šifra se automatski dodeljuje. Lokacija ima tri polja: „Magacin / zona" (obavezno), „Polica" i „Broj" (nisu obavezni), čuva se npr. kao „Glavni magacin / A / 12". Predlažu se nazivi magacina koji se već koriste u pogonu, a ispod su postojeće lokacije dela; klik ih popunjava. Ista šifra može imati više lokacija i zbirnu količinu. Izmena naziva ili modela ne menja stanje zaliha. **Jedinice** su kom, set, uređaj, m, kg i l, biraju se pri dodavanju ili izmeni dela; deo koji nikad nije primljen može da promeni jedinicu i u prozoru „Prijem", ali ne posle prvog prijema. Komadi, kompleti i uređaji su celi brojevi; metri, kilogrami i litri mogu imati decimale. Negativne zalihe nisu dozvoljene.

U detaljima su odvojena polja „Glavni tehnički podaci" i „Proizvođač"; dugi parametri se prikazuju u više redova. Model, parametre i proizvođača prepišite iz izvora. Pri izboru opreme i u detaljima vide se područje, šifra i naziv. Za isti naziv proverite pogon i područje, bez nagađanja. Ugrađena količina opisuje konfiguraciju opreme i nije stanje u skladištu.

**Podaci za dopunu:** osim naziva i modela / specifikacije, proizvođač, glavni tehnički podaci i odgovarajuća oprema mogu za sada ostati prazni. U spisku delova svaki red pokazuje šta nedostaje (npr. „Nedostaje: proizvođač, parametri, oprema"; prazan model se takođe prikazuje). U padajućoj listi „Podaci: svi" na traci izaberite „Podaci za dopunu" (nedostaje bilo šta) ili samo „Nedostaje: proizvođač", „Nedostaje: parametri" itd. Kada popunite polje, oznaka odmah nestaje, bez provere. Za dopunu više delova odjednom: filtrirajte, u „Excel uvoz / izvoz" kliknite „Izvezi stanje" (izvoze se samo filtrirani delovi), u prvom listu dopunite proizvođača, parametre itd., zatim izaberite „Uvoz podataka o delovima", učitajte, pregledajte i potvrdite — menjaju se samo podaci, količine iz tabele ne menjaju zalihe. Na računaru, ako imate pravo izmene, klik na oznaku otvara izmenu dela.

**Materijal za zadatak knjiži se samo jednom:**
1. U odgovarajućoj opremi dela izaberite kuglični mlin. Pri pravljenju remontnog projekta izaberite mlin; podzadaci nasleđuju opremu. U zadatku se prvo nude njeni delovi, a možete pretražiti i sve delove.
2. U materijalu zadatka potražite model, na primer `6ES7532-5HF00-0AB0`, izaberite lokaciju i količinu 1, pa „Zatraži materijal". Ovo rezerviše raspoloživu količinu. Zadatak i zalihe prikazuju isti zahtev koji čeka potvrdu.
3. Ovlašćena osoba bira „Potvrdi izdavanje" na istom zahtevu. Ponovljena potvrda, pokušaj ili druga ulazna strana ne skidaju količinu ponovo. Ne pravite posebno ručno izdavanje za istu upotrebu: sistem vraća postojeći zapis. Dodatnu količinu izričito dodajte, uz razlog, samo kad zaista treba još materijala.
4. Ako ima 5 komada, zahtev za 1 daje: stanje 5, rezervisano 1, raspoloživo 4. Potvrda daje: stanje 4, rezervisano 0, raspoloživo i dalje 4. Otkazivanje zahteva oslobađa rezervaciju.
5. Neupotrebljen i ispravan višak vratite preko prvobitnog izdavanja, najviše do preostale količine. Predaja i nastavak rada čuvaju istoriju materijala cele radne celine bez novog skidanja. Izbor opreme samo preporučuje delove i ne izdaje ih automatski.

I ručni zahtev sa strane zaliha prolazi istu potvrdu. Popis unosi stvarnu količinu i razlog, pa pravi korektivni zapis; ne prepisuje istoriju i ne sme spustiti stanje ispod rezervisane količine. Premeštanje čuva ukupan broj. Ovlašćena ispravka stornira prijem, popis ili premeštanje, uz očuvan original; za izdat materijal koristite povrat.

**Excel:** preuzmite `.xlsx` šablon na izabranom jeziku, popunite, učitajte za pregled, proverite greške sa brojevima redova i potvrdite. Neispravna serija ne upisuje ništa. Podaci o delovima, početno stanje i popis su odvojeni. Podaci ne menjaju količine; početno stanje važi samo za nekorišćene lokacije i ista serija se ne knjiži dvaput. Popis sadrži verziju, pa se pri naknadnoj promeni zaliha mora ponovo proveriti. Šifre unosite kao tekst da sačuvate početne nule. Izvoze se detaljno / zbirno stanje, promene zaliha i popisni list. Šabloni podataka o delovima i izvoz zaliha sadrže tehničke podatke i proizvođača. Stari šabloni bez ovih kolona ostaju upotrebljivi; prazna polja pri izmeni ne brišu postojeće podatke.

**Provera i spajanje postojećih duplikata**

Pokrenite proveru problema rezervnih delova u izabranom pogonu i izaberite „Samo duplikati”. Proveravaju se aktivni delovi. Isti proizvođač i kataloški broj ili isti naziv, model, proizvođač i popunjeni tehnički podaci ukazuju na verovatan duplikat. Kataloški broj nije obavezan. Proverite i isti naziv i model ili isti model različitih proizvođača. Provera ne menja zalihe.

Izaberite „Uporedi i spoji” i odaberite šifru koju zadržavate. Ako su delovi različiti, unesite napomenu i označite stavku kao rešenu. Različiti proizvođači, kataloški brojevi ili jedinice mere, nevažeća oprema i neslaganje zaliha sprečavaju spajanje. Za potvrdu su potrebne dozvole za upravljanje delovima i korekciju zaliha. Ako dođe do izmene, ponovite pregled.

Zadržavaju se podaci i minimalna zaliha glavnog dela. Dopunjavaju se prazna polja i objedinjuje oprema. Količine i rezervacije se sabiraju po lokaciji. Istorija potrošnje i promena ostaje sačuvana. Starom šifrom možete pronaći glavni deo. Za novi uvoz koristite glavnu šifru. Lista duplikata se osvežava automatski. Pre potvrde proverite da količine zaista postoje zasebno. Nema direktnog poništavanja.

**Uvoz delova bez šifre**

Za nove delove ili delove bez šifre unesite naziv i model. Proizvođač, kataloški broj proizvođača, tehnički podaci i oprema nisu obavezni. Šifre i kataloške brojeve unesite kao tekst da sačuvate početne nule.

Uneta šifra ima prednost u izabranom pogonu. Bez šifre se prvo porede proizvođač i kataloški broj, zatim naziv, model i proizvođač. Ako postoji jedno aktivno podudaranje, dopunjavaju se prazna polja, a minimalna zaliha se čuva. Bez kandidata se dodeljuje nova šifra. Za nejasna podudaranja izaberite deo ili potvrdite novi i ponovite pregled. Neaktivni delovi se ne mogu izabrati. Ako ima više od 50 kandidata, unesite proverenu šifru u Excel.

Redovi za isti deo se spajaju. Razlike u podacima ispravite u tabeli. Oprema se podrazumevano dodaje. Zamena uklanja veze sa nenavedenom opremom samo ako je oprema uneta. Proverite redove i izmene veza pre potvrde. Ponovite pregled ako se podaci promene. Uvoz podataka o delovima ne menja količine i rezervacije.

**Zaštita od slučajnih grešaka: provera pre čuvanja i poništavanje**

- Kada pri izmeni rezervnog dela ili dela opreme kliknete na „Sačuvaj”, prvo se prikazuje „stara vrednost → nova vrednost”. Podaci se upisuju tek posle „Potvrdi i sačuvaj”; „Nazad na izmenu” vraća na unos. Za opremu se navodi šta se uklanja i šta se dodaje. Ako nema izmena, prozor se samo zatvara.
- Ako pre čuvanja kliknete na „Otkaži”, „×” ili pritisnete Esc, sistem pita: „Nastavi unos” ili „Zatvori bez čuvanja”.
- Posle čuvanja se pri dnu strane pojavljuje **„Poništi ovu izmenu”**. Dugme ostaje dok ste na toj strani, nestaje kada je napustite ili osvežite i važi samo za poslednju izmenu. Prvo se prikazuje šta će biti vraćeno, a zatim kliknite na „Potvrdi poništavanje”. Isto važi i za oznaku da rezervni deo nije potreban. Izmenu može da poništi samo osoba koja ju je napravila, i to dok je neko drugi ne promeni. Slike se ne vraćaju. Grupna obrada, uklanjanje veze uz napomenu i spajanje nemaju poništavanje.
- Ako dve osobe istovremeno menjaju isto polje, druga vidi „Nije sačuvano: neko drugi je izmenio ovaj zapis”. Ničiji podaci nisu prepisani. Prepišite svoj unos, zatvorite prozor i ponovo ga otvorite.

**Nepravilnosti i ručna provera**

Otvorite „Nepravilnosti" za nalaze „Za proveru", pređite na „Rešeno" ili pretražite probleme, izvore i napomene. Zapis čuva prvobitni problem, izvornu datoteku / list / red i izvorne podatke. Ovlašćena osoba preko „Nova napomena" dodaje nalaz, a preko „Napomena i obrada" beleži rezultat, povezuje deo ili opremu i menja stanje. „Izmeni deo" otvara stvarne podatke dela radi ispravke parametara, proizvođača ili veze sa opremom. Sama izmena napomene ne menja podatke dela ni zalihe. Pretraga obuhvata problem, izvor i napomenu, kao i šifru, naziv i model rezervnog dela i šifru i naziv opreme (na sva tri jezika); uz pretragu ili filter prikazuje se i „Pronađeno: N”.

**U čemu je problem**: ispod svakog nalaza kliknite „▸ U čemu je problem”. Prikazuje se o kom rezervnom delu ili delu opreme je reč, koji model i proizvođač su sada uneti i u čemu je razlika. Slični modeli su navedeni, različiti znakovi su crveni, a pored su dugmad „Izmeni rezervni deo” i „Izmeni deo opreme”; mogući duplikati prikazuju se uporedo. U prozoru za izmenu polje koje treba ispraviti je crveno i ima predlog; predlog se upisuje tek kada kliknete na njega, a važi tek posle čuvanja. Kada je unos ispravan, crvena oznaka odmah nestaje. Posle čuvanja sistem ponovo proverava samo taj nalaz i sam ga označava kao rešen ako problema više nema. Ako među odgovarajućom opremom ima isključene, uklonite je ponuđenim dugmetom pa sačuvajte. Slični modeli su samo pomoć: pre izmene proverite stvarni deo. Izvorni podaci su na dnu, pod „Prikaži izvorne podatke”.

**Po vrsti i grupna obrada**: padajuća lista „Sve vrste" prikazuje koliko ima stavki svake vrste za trenutni filter (npr. „Rezervni deo nema odgovarajući deo opreme 31", „Ručni unos · Usklađenost zaliha 3"); izaberite jednu vrstu da vidite samo nju. Ovlašćena osoba označava stavke levo u tabeli (na telefonu u gornjem levom uglu kartice) ili klikne „Izaberi sve po filteru (N)" (ne samo ovu stranu), a zatim:
- „Označi kao rešeno" / „Ponovo otvori": posle potvrde menja sve odjednom.
- „Dodaj napomenu": napomena se dodaje posle postojeće, ništa se ne briše.
- „Ukloni vezu uz napomenu": obrađuje samo izabrane stavke tipa „rezervni deo nema odgovarajući deo opreme" i „odgovarajuća oprema sadrži isključenu opremu" (isto kao za jednu stavku); ostale vrste se preskaču.

Na kraju se prikazuje koliko je obrađeno i koliko preskočeno (već u tom stanju ili ne odgovara). Najviše 5000 stavki odjednom.

Osobe sa pravom upravljanja delovima biraju „Pokreni proveru" radi provere podataka o delovima, opreme, veza zadataka / projekata / radnika i usklađenosti stanja, rezervacija i prometa svog pogona. Administrator sistema dodatno proverava uloge / naloge, verziju migracije baze, kao i postojeće informacije o rezervnim kopijama i disku. Strana prikazuje stvarno proverene oblasti i vreme završetka. Provera beleži nalaze i ne menja automatski količine, pripadnost opreme ili izvorne podatke.

Za podatke o delu provera traži samo **naziv i model / specifikaciju** (dovoljno da se deo nađe među postojećim delovima). Šifra, proizvođač, glavni tehnički parametri i odgovarajuća oprema mogu ostati prazni i ne izazivaju upozorenje; šta nedostaje vidi se u „Spisku delova" preko „Podaci za dopunu" (vidi gore).

**Delovi opreme i rezervni delovi moraju da se poklapaju**: ako deo opreme ima isti „Model / tip” i „Proizvođač” kao neki rezervni deo (bez obzira na velika / mala slova i razmake), to je ista stvar (ako kod dela opreme nije upisan proizvođač, gleda se samo model; „待确认”, „-” i slično se ne računaju). U listi delova opreme kolona „Rezervni deo” prikazuje odgovarajući rezervni deo i raspoloživu količinu, a u detaljima rezervnog dela „Koristi se na delovima opreme” pokazuje na kojoj opremi i kom delu se koristi. Ako samo jedna strana ima sliku, koristi se ta slika, ne morate je dodavati ponovo. Provera upozorava:
- deo opreme nema odgovarajući rezervni deo ili nema unet model / specifikaciju. Za delove koji se ne drže na zalihi (npr. bubanj) u „Izmeni deo” označite „Nije potreban rezervni deo” i upozorenja više nema.
- rezervni deo nema odgovarajući deo opreme (nijedan deo aktivne opreme nema isti model i proizvođača).
- oprema je isključena (ukinuta), a rezervni deo je još vezan za nju.

Za poslednja dva u „Upozorenjima” kliknite „Ukloni vezu uz napomenu” i upišite razlog (podrazumevano „Oprema je ukinuta”): isključena oprema i oprema iz drugog pogona uklanjaju se iz odgovarajuće opreme, razlog se čuva u polju „Razlog zašto nema dela opreme”, upozorenje se zatvara i provera ga više ne prijavljuje. Upozorenje nestaje samo posle ovog koraka; da bi se opet prijavljivalo, ispraznite razlog u izmeni rezervnog dela.

Ponovljena provera koristi isti zapis problema. Nalaz automatske provere prelazi u „Rešeno” kad sledeća provera potvrdi ispravku. Nalaz koji ste u „Napomena i obrada” označili kao „Rešeno” ostaje zatvoren dok je problem potpuno isti. Ponovo se otvara samo ako se problem promeni (na primer nedostaje još jedan podatak ili se promeni razlika u količini) ili se ponovo pojavi posle popravke. Za uvezene nalaze vezane za aktivan deo ovog pogona provera označava kao „Rešeno” jasno prepoznatljive stare podsetnike „资料待补” / „备件资料缺少”, uz čuvanje originalnog teksta, izvornih podataka i napomena; ako i dalje nedostaje naziv ili model, provera na to podseća posebno. Ručni unosi, mapiranje opreme, nepovezani delovi i neprepoznati uvezeni nalazi i dalje traže proveru. Ručne i uvezene napomene i njihovo stanje obrade ostaju sačuvani. Globalne nalaze o ulogama / nalozima, bazi i rezervnim kopijama / disku vidi samo administrator sistema; nalazi trenutnog pogona prikazuju se prema pravima pregleda.

**Kompatibilnost nadogradnje:** tehnički podaci sačuvani u ranijim napomenama u kompatibilnom formatu pri nadogradnji prelaze u nova polja, uz sačuvan izvor. Detalji i obrazac prikazuju samo napomenu koju je korisnik uneo; njeno čuvanje ne briše interne izvorne podatke. Ugrađene količine se ne pretvaraju u skladišne zalihe i ne prepisuju se prijemi, izdavanja ili popisi.

Promene zaliha potvrđuju se uz mrežu. Bez mreže podaci mogu biti keširani; sačuvan unos nije uspešno izdavanje. Po povratku veze osvežite raspoloživu količinu i potvrdite.

### 10.3 Topologija mreže
Na računaru: pređite mišem preko „Topologija" i izaberite „Topologija mreže". Na telefonu: „Još" → „Topologija mreže". Evidencija je jedna za celu fabriku. Jezik prati jezik sistema, a napomene ostaju na izvornom jeziku.

- **„Mapa"**: optički kablovi između zona i ka drugim mestima. Klik na zonu prikazuje detalje, dvoklik otvara šemu.
- **„Šema zone"**: „Topologija" pokazuje odakle dokle ide linija, „Paneli u ormaru" pokazuje portove po ormarima. Klik na uređaj pokazuje njegove veze, klik na port celu liniju.
- **Izmena veza na šemi** (potrebna je dozvola za izmenu): u „Šema zone" kliknite „Izmena veza". Prevucite od jednog porta do drugog da dodate vezu; kliknite liniju i prevucite tačku na njenom kraju na drugi port da premestite taj kraj. Zeleni okvir označava portove koji mogu da se koriste. Na telefonu dodirnite dva porta jedan za drugim. Klik na port koji već ima vezu nudi šta možete da premestite ili obrišete.
  - Drugi kraj u drugoj zoni: kliknite prvi port, pređite u tu zonu i kliknite drugi, ili izaberite „Izaberi sa liste…".
  - Proverite oba kraja u prozoru; ništa se ne menja dok ne potvrdite. „Poništi" vraća izmenu, a na kraju kliknite „Sačuvaj". Nove veze počinju kao „Za proveru".
  - **Tip kabla se popunjava automatski** prema optičkim / bakarnim portovima i tome da li su ormar i zona isti: spojni kabl, kabl između ormara, spoljni kabl ili mrežni kabl. Možete izabrati drugi. Ako je jedan kraj optički, a drugi bakarni, tip birate sami.
- **Povezivanje kablova na mapi** (potrebna je dozvola za izmenu): kliknite „Povezivanje kablova" i prevucite od jedne zone do druge (na telefonu dodirnite dve zone). Izaberite razdelnik i prvi port na oba kraja i broj vlakana, proverite svako vlakno i kliknite „Poveži". Zauzeti portovi i portovi koji već imaju kabl nisu označeni.
  - Razdelnik ili port još nije poznat: ostavite prazno i upisuje se samo trasa. Kasnije kliknite liniju i izaberite „Poveži portove".
  - Ka mestu van evidencije: kliknite zonu, zatim „Spoljno mesto…" i upišite naziv.
  - Premeštanje: kliknite liniju i prevucite tačku na njenom kraju na drugu zonu ili desno izaberite kraj koji premeštate. Ako na liniji ima više kablova, sistem pita koji. „Ukloni…" je desno.
- **Pretraga**: upišite naziv uređaja, IP, broj kabla ili mesto i pritisnite Enter.
- **„Uređaji", „Veze", „Trase optike", „Stavke za proveru"**: šeme se crtaju iz ovih tabela. Kliknite ćeliju da je izmenite; „Poništi" vraća izmenu.
- **„Nova numeracija kablova"** (za one koji smeju da menjaju): dugme iznad tabele „Veze". Broj je „engleski naziv pogona-vrsta kabla-redni broj", npr. `Grinding-FOUT-001`: FOUT spoljni optički kabl, FCAB optički kabl između ormara, FPAT optički spojni kabl, ETH mrežni kabl, MISC ostalo; pogon je zona uređaja na kraju A. Nazivi pogona i oznake vrsta mogu da se promene, a ispod se za svaki kabl vide stari i novi broj. Proverite, kliknite „Primeni", pa „Sačuvaj". Stari broj ostaje u koloni „Stari broj" i može da se traži; nalepnice na terenu menjate sami. Nove veze same dobijaju broj po ovom pravilu; ponovno pokretanje menja samo brojeve koji ne odgovaraju pravilu. Oznake su interno pravilo fabrike; na izvezenim CAD crtežima objašnjene su u legendi.
- **„IP adrese"**: jedan red za svaku adresu, filter po mreži, a kolona „Kontrola" označava ponovljene i neispravne adrese. Kliknite „Uvezi IP tabelu", izaberite svoj Excel (.xlsx, .xls, .csv), proverite gde ide svaka kolona, kliknite „Uvezi", pa „Sačuvaj". Ponovni uvoz samo dopunjava i ažurira iste adrese, ne briše druge redove; kolone sa lozinkama se ne uvoze. „Preuzmi iz spiska uređaja" dodaje adrese upisane u nazivima uređaja; „Preuzmi prazan šablon" daje praznu tabelu.
- **„Sačuvaj"**: tek tada izmene vide svi. Ako napustite stranu bez čuvanja, sistem pita, a izmene ostaju kao nacrt. Ako je neko pre vas sačuvao novu verziju, ništa se ne prepisuje, već se traži ponovno učitavanje.
- **„Istorija verzija"** (u „Podešavanja"): šta je menjano i vraćanje starije verzije (posle vraćanja kliknite „Sačuvaj").
- **Izvoz**: „Fajl" → „Izvezi xlsx" ili „Preuzmi HTML" (rad bez mreže); „Šema zone" → „Izvoz" za CAD na kineskom, engleskom, srpskom ili dvojezično.
- **Prvo korišćenje**: osoba sa pravom izmene i uvoza bira „Fajl" → „Uvezi HTML evidenciju", bira stari fajl, potvrđuje i klikne „Sačuvaj".

Prava su u „Uloge i prava": „Topologija mreže: pregled" imaju svi, a „Topologija mreže: izmena" podrazumevano samo administrator sistema. Za izvoz i uvoz datoteka postoje posebna prava „Obe topologije: izvoz” i „Obe topologije: uvoz datoteka”, takođe podrazumevano samo za administratora sistema; za uvoz je potrebno i pravo izmene.

### 10.4 Topologija video-nadzora
„Topologija“ → „Topologija video-nadzora“ (na telefonu: „Još“). Postoji jedna za celu fabriku. Jezik prati sistem; nazivi kamera ostaju u originalu.

- **Boje veza**: plava je bakarni kabl, zlatna je optika, crvena isprekidana linija znači „za proveru“. Dok se ne promeni, veza sa uređajem u drugoj oblasti prikazuje se kao optika, a u istoj oblasti kao bakar. Za izmenu kliknite na uređaj i desno izaberite u polju „Kabl do nadređenog“; čuva se automatski i može da se opozove. Ako se promeni nadređeni uređaj, ponovo važi pravilo. Deo linije koji deli više uređaja prikazuje se kao optika ako je bar jedna veza optička.
- **Pretraga**: sva polja za pretragu rade isto. Prvo su stavke koje počinju unetim tekstom, a pronađena slova su označena narandžasto; pogoci u sredini reči su na kraju (za „MI“, KeraMIcka je poslednja). „MI-“ sa crticom daje samo nazive koji počinju sa MI-. „D1“ daje D01, pa D10–D19; „D01“ daje samo D01. Više reči razdvojenih razmakom moraju sve da se poklope; kvačice nisu obavezne. U „Neraspoređeno“ su delimična poklapanja ispod napomene i „Izaberi sve“ ih preskače.
- **Dodela neraspoređenih IP adresa**: kliknite „Neraspoređeno“, filtrirajte, pa označite stavke ili „Izaberi sve“. Izabrane ostaju na vrhu i kad se filter promeni; skinite oznaku sa nepotrebnih ili kliknite „Poništi izbor“; pražnjenje polja za filter takođe poništava ceo izbor. Izaberite uređaj, kliknite „Dodeli uređaju“, proverite spisak IP adresa i uređaj, pa kliknite „Dodeli“. „Opozovi“ vraća nazad.
- **Pregled**: točkić za zumiranje, prevlačenje za pomeranje (telefon: pomeranje jednim prstom, zumiranje sa dva prsta), izbor oblasti ili pretraga po broju, delu IP adrese, nazivu ili oblasti. Klik na uređaj otvara desno panel sa IP adresama, nadređenim uređajem i fotografijama; zatvara se klikom na prazno mesto, dugmetom „Zatvori“ ili tasterom Esc. U kom okviru pogona se oblast crta određuje polje **Pogon** u podešavanjima oblasti, a ne naziv, pa promena naziva ne pomera oblast. Za promenu: klik na naziv oblasti → Podešavanja oblasti → izaberite Pogon → Primeni. Karta prvo prikazuje pregled; ponovo kliknite Primeni da sačuvate. Veze ostaju iste. Za oblasti van pogona izaberite Bez pogona. Polje **Red** se menja na isti način: Glavni proces za oblasti kao što su drobljenje, flotacija i odvodnjavanje, a Pomoćna oblast za oblasti kao što je obrada vode, koje se crtaju u donjem redu. Za novu oblast treba popuniti oba polja; podrazumevana je Pomoćna oblast.
- **Izmene**: dodavanje je u traci na vrhu („＋ Dodaj“), sve ostalo je u panelu desno i čuva se automatski kad napustite polje. Izmenu poništava „Opozovi“ u traci na vrhu. Uređaj se premešta dugmetom ili prevlačenjem na crtežu (na telefonu prvo zadržite prst na uređaju oko pola sekunde).
- **Naslovi grupa**: kod nekih uređaja jedan red sa naslovom okuplja više IP adresa (na primer „No.1 Switch“). Ako vam taj red ne treba, kliknite „Obriši samo naslov, zadrži IP“ pored njega. IP adrese tada stoje direktno pod uređajem, sa istim podacima, fotografijama i redosledom, a „Opozovi“ vraća naslov. „Obriši naslov i IP adrese“ briše i IP adrese ispod njega.
- **Neraspoređeno**: IP adrese koje još nisu povezane sa uređajem. **Provera podataka**: podsetnici, npr. duple IP adrese; ništa se ne menja automatski.
- **Uvoz / izvoz** (jedan meni u traci na vrhu):
  - „Preuzmi HTML“: verzija za pregled bez mreže, jedna datoteka. Otvara se u Chrome-u i prikazuje sve uređaje, IP adrese i fotografije, sa pretragom, zumiranjem i izborom jezika. Samo pregled.
  - „Izvezi CAD crtež“: ZIP. Prvo ga raspakujte, pa otvorite .dxf u programu ZWCAD ili AutoCAD (može da se sačuva kao DWG). Fascikla `photos` mora da stoji pored njega, inače se fotografije ne vide.
  - „Izvezi Excel“ / „Uvezi Excel“: spisak IP adresa; pri uvozu se prvo prikazuju razlike.
  - „Izvezi podatke“ / „Uvezi podatke“: cela rezervna kopija ili prenos u drugi sistem; uvoz zamenjuje celu šemu.
- **„Istorija verzija“**: ko je, kada i koliko menjao; „Vrati ovu verziju“ vraća staro stanje.
- **Neko je sačuvao pre vas**: pojavi se crvena traka. Izaberite „Preuzmi moje izmene“, pa „Učitaj najnoviju verziju“. Izmene bez mreže ostaju na računaru i čuvaju se kad se veza vrati.
- **Prenos u drugi sistem**: „Izvezi podatke“ u meniju za uvoz / izvoz, pa „Uvezi podatke“ u drugom sistemu. Prenose se crtež, fotografije i nazivi na sva tri jezika. Ako tamo već ima podataka, sistem upozorava da će biti zamenjeni. Za prvi uvoz može i stari samostalni HTML.

**Ko može da menja.** Podrazumevano svi mogu da gledaju, a samo administratori sistema mogu da menjaju, izvoze i uvoze (izvoz i uvoz su posebna prava „Obe topologije: izvoz” i „Obe topologije: uvoz datoteka”). Ko nema pravo, ne vidi dugmad za izmene, a server odbija njegove izmene. Da bi i drugi mogli da menjaju, administrator sistema otvara „Upravljanje" → „Nalozi i prava" → „Uloge i prava":

- **Rukovodioci**: izaberite „Upravnik grupe", otvorite „Topologija", postavite „Topologija video-nadzora: izmena" na „cela fabrika" i kliknite „Pregledaj i sačuvaj". Šema je jedna za celu fabriku, pa svaki upravnik grupe tada može da menja celu šemu.
- **Određene osobe**: napravite novu ulogu, postavite „Topologija video-nadzora: izmena" na celu fabriku i sačuvajte, pa u spisku radnika dodelite tu ulogu osobi. Svako ima samo jednu ulogu, zato pri pravljenju nove pod „Početna prava" izaberite dosadašnju ulogu te osobe, pa podesite isti način prijave.

**Posle postavljanja sistema na novi server** šema je prazna. Podatke uvezite jednom:

1. U starom sistemu kliknite „Izvezi podatke". Dobijate jednu `.json` datoteku (sa fotografijama, može imati desetine MB).
2. U novom sistemu se prijavite nalogom koji ima pravo izmene, otvorite „Topologija video-nadzora", kliknite „Uvezi podatke" i izaberite datoteku.
3. Poruka prikazuje broj uređaja, IP adresa i fotografija. Uporedite ih sa starim sistemom, pa potvrdite.
4. Proverite nekoliko uređaja: IP adrese, fotografije i nazive na sva tri jezika. Prava uloga nisu u datoteci; podesite ih ponovo u novom sistemu.

Izvezene datoteke (i preuzeti HTML) sadrže stvarne IP adrese i fotografije sa terena. Ne objavljujte ih javno.

### 10.5 MPP MES (ranije WinCC nadzor)
„MPP MES”, dugme u gornjem redu strane „Flotacija” i stavka u gornjem meniju grupe (na telefonu u „Još”). Kolektor šalje podatke iz WinCC-a na ovaj server, samo u jednom smeru, a pregledaju se na stranici. **Podaci se samo gledaju, opremom se odavde ne upravlja.** Na početku stranicu vidi samo administrator sistema. Drugim ulogama pristup se daje u „Uloge i prava → MPP MES”.

- **Gore desno** je stanje svakog izvora i koliko je podataka primljeno u poslednjih sat vremena. Kod „Prekid veze” i „Podaci ne stižu” uređaji na šemi izblede i umesto vrednosti stoji „—”. Stare vrednosti se ne prikazuju kao trenutne.
- **Šema procesa**: zeleno radi (i pokreće se), sivo stoji, crveno trepće kad je kvar, izbledelo nema podatke. Uvećajte točkićem ili sa dva prsta, pomerajte prevlačenjem (najviše se umanjuje do cele šeme; van šeme se ne može). Kliknite uređaj da vidite vrednosti, pa „Prikaži trend”; **dvoklik na uređaj odmah otvara trend**. „Ceo ekran” ostavlja samo šemu i red za izbor šeme; na telefonu se prikaz sam okreće vodoravno (držite telefon položeno). Vraćate se dugmetom „Izađi iz celog ekrana” ili tasterom za nazad. Pored „Radi”, „Stoji” i „Kvar” stoji broj uređaja na ovoj šemi; klik vodi na jedan od njih, sledeći klik na naredni. Znak ⚠ uz naziv šeme pokazuje broj kvarova na njoj. „‹” i „›” menjaju šemu. Na računaru, tabletu i otvorenom preklopnom telefonu, u prikazu preko celog ekrana (kad ima više šema) sve šeme su poređane kao dugmad iznad šeme; klik prelazi na izabranu, a crveni broj je broj kvarova na njoj. Dugmad sa isprekidanim okvirom su paneli podataka i otvaraju se u prozoru.
- **Nađi uređaj**: kliknite „Nađi uređaj” (ili taster `/`) i upišite deo naziva ili oznake. Možete prikazati i samo „Kvar”, „Nema podataka” ili „Nije povezano još”. Pretražuju se sve šeme, a klik vodi na uređaj.
- **Preuzmi HTML** (potrebno je pravo „MPP MES: izvoz”; uz pravo izmene je u „Upravljanje šemama”): šema i trenutne vrednosti u jednoj datoteci koja se otvara i bez mreže. Sadrži stvarne oznake, zato je ne objavljujte.
- **Lista**: pretraga oznaka i naziva. „Samo neispravno” ostavlja loše, neosvežene i vrednosti van granica. Označite do 8 tačaka, pa „Prikaži trendove”. Tačke koje ne trebaju označite i kliknite „Isključi izabrane” (uz pravo izmene): više se ne prikazuju, ne beleže i ne daju alarme, a istorija ostaje. Nalaze se pod „Isključene tačke”, a vraća ih „Vrati izabrane”.
- **Komentar**: kada promenljiva ima komentar, on se prikazuje u listi, šemama, trendovima, alarmima i izveštajima; bez njega se prikazuje naziv promenljive. U listi kliknite „Izmeni” i unesite ga na jednom jeziku, ostala dva se prevode automatski, a prevod možete ispraviti. Ako izmenite samo jedan jezik, ostala dva se ponovo prevode; ako to ne želite, isključite „Ako je izmenjen samo jedan jezik, ponovo prevedi ostala dva”.
- **Izvezi promenljive, Uvezi promenljive**: iznad liste; potrebna su prava „MPP MES: izvoz” i „MPP MES: uvoz”, podrazumevano samo administrator sistema. Isto pravo za izvoz važi i za CSV krivih. Izvoz čuva filtrirane tačke u CSV. Izmenite ga u Excelu, pa kliknite „Uvezi promenljive” (uz pravo izmene); povezuje se po nazivu promenljive u prvoj koloni. Komentar se unosi u kolonu Comment na jednom jeziku. Prvo se prikaže šta će se izmeniti, a čuva se tek na „Uvezi”. Redovi koji se odnose na istu promenljivu ili čiji se broj kolona ne slaže sa zaglavljem ne uvoze se i posebno su označeni. Ako je naziv promenljive samo broj (npr. 001), Excel pri običnom otvaranju briše početne nule; koristite „Podaci → Iz teksta/CSV” i prvu kolonu postavite kao tekst. Prazna polja se ne menjaju; postojeći komentari ostaju, osim ako uključite „Zameni i postojeće komentare”. Promenljive kojih nema u sistemu se ne dodaju, prvo ih dodajte u kolektoru. Ostali jezici se prevode u pozadini, za nekoliko stotina tačaka to traje nekoliko minuta.
- **Preuzimanje komentara iz WinCC-a**: ① U MICA kliknite „Izvezi promenljive”, zatim „Uvezi promenljive → Preuzmi skriptu za WinCC komentare”. ② Oba fajla prenesite na računar sa WinCC projektom i, pod Windows nalogom kojim se projekat otvara, desnim klikom pokrenite skriptu („Run with PowerShell”) i izaberite taj CSV; ako tabela ima više izvora, unesite oznaku izvora za taj računar i pokrenite skriptu posebno na svakom WinCC-u. Skripta samo čita i ništa ne menja u WinCC-u. ③ Dobijeni `wincc-comments-….csv` vratite i kliknite „Uvezi promenljive”. Komentari promenljivih postoje od verzije WinCC V7.4 SP1. Ako skripta ne radi, izvezite promenljive iz WinCC-a u CSV (naziv u prvoj koloni) i uvezite taj fajl.
- **Trendovi**: svaka tačka ima svoj red, a vremenska osa je zajednička. Pređite mišem za vrednost u tom trenutku. Gde podaci nisu stigli linija je prekinuta, to nije nula. Poslednji minut je najpre isprekidana linija, a kad se sačuva postaje puna. Prevucite mišem levo-desno (na telefonu prstom po vremenskoj osi) za drugo vreme, „＋” i „－” menjaju raspon, a „Uživo” vraća na sadašnjost. „Izvezi CSV” otvara se u Excelu.
- **Prozor trenda**: otvara se dvoklikom na uređaj, a šema iza njega se i dalje osvežava. Pomerajte ga za naslov, veličinu menjajte u donjem desnom uglu; na telefonu stoji u donjoj polovini ekrana. Pređite levo-desno preko krive za vrednosti. Gore označite signale koje želite; kad je „Poređenje” uključeno, dvoklik na drugi uređaj dodaje i njegove krive (najviše 8). Dvoklik radi i na vrednostima u panelu podataka.
- **Podešavanje prikaza** (uz pravo izmene): prvo podesite „Cela fabrika (podrazumevano)”. Za poseban pogon izaberite ga pod „Za koga”, označite „Posebno” i izmenite. Možete odrediti koje šeme pogon vidi, da li se u nazivu šeme prikazuju prefiks (naziv fascikle) i sufiks (npr. „.json”), koje strane i kolone se vide i drugo. Za zaposlene važi pogon kome pripada njihova jedinica. Ograničavaju se samo šeme, ne i lista tačaka i trendovi.
- **Izlaz podataka (API)** (administrator sistema, na dnu strane „Podešavanja”): za čitanje podataka iz drugih sistema. „Dodaj sistem” pravi ključ koji se prikazuje samo jednom, pa ga odmah kopirajte. „Dodaj odredište” redovno šalje najnovije vrednosti na zadatu adresu; prvo kliknite „Probno slanje”. Podaci se samo čitaju, opremom se ne upravlja.
- **Grupe trendova**: izaberite tačke i period, pa „Sačuvaj kao grupu” i upišite naziv. Kasnije je dovoljno izabrati grupu; posle izmene tačaka kliknite „Ažuriraj grupu”. Grupe i poslednji izbor vezani su za vaš nalog i dostupni na svakom računaru, a drugi ih ne vide.
- **Alarmi**: tri kartice.
  - **Aktivni kvarovi**: kvarovi koje javlja sam WinCC i koji još traju, najnoviji na vrhu, osvežavaju se sami. Poruka je prikazana kao u WinCC-u. Potvrđuje se u WinCC-u, ovde se samo gleda.
  - **Istorija kvarova**: kada se kvar pojavio, kada je potvrđen i kada je prestao. Pretraga po tekstu, izvoru, vrsti i datumu.
  - **Granice i prekidi veze**: ono što utvrđuje ovaj sistem: prekidi i ponovno uspostavljanje veze, i tačke van zadatih granica, sa trajanjem u sekundama.
- **„WinCC kvarovi” pri vrhu**: broj aktivnih kvarova i najnoviji kvar, vidi se i preko celog ekrana. Klik otvara spisak. Na telefonu su samo zvono i broj. Ako piše „Možda nije ažurno”, poruke iz WinCC-a trenutno ne stižu; razlog se vidi kad se zadrži pokazivač miša. Red se pojavljuje tek kad se u programu za prikupljanje uključi prijem WinCC poruka.

**Crtanje šeme** (uz pravo izmene, na računaru): kliknite „Izmeni šemu”, levo izaberite simbol i prevucite ga na mesto. Za flotaciju postoje tri simbola: „Flotaciona ćelija”, „Četvrtasta ćelija” (može se ređati jedna do druge) i „Okrugla ćelija”. Za dodavače postoje „Vibracioni dodavač” i „Člankasti dodavač”, a „Vertikalna potopna pumpa” ima i jamu sa nivoom. Za „Merač protoka” i „Transmiter” izaberite samo „Prikaz vrednosti”; očitavanje je pored simbola. Desno upišite naziv i u „Signal rada”, „Signal kvara”, „Nivo” i „Prikaz vrednosti” izaberite tačku. „Crtaj cev”: klik dodaje tačku, dvoklik završava. Na kraju „Sačuvaj”, a grešku vraća „Poništi”. Ventili su „Ventil”, „Elektromotorni ventil”, „Pneumatski ventil” i „Pločasti zasun”: signal rada znači otvoren, sivo je zatvoren. Za nivo izaberite signal i upišite „Prazno” i „Puno”; tečnost se crta srazmerno, na primer za prazno 0, puno 5 m i trenutno 2 m do 40%. „Boja tečnosti” se bira po posudi ili za sve posude na šemi. Ne birajte crvenu, ona znači kvar. Ako je simbol pogrešan, kliknite uređaj i desno ga promenite u „Zameni simbol”; položaj, naziv i signali ostaju. Prvi put možete da izaberete „Počni od primera”. Ako jedan signal sadrži više stanja (statusna reč), u „Bit u statusnoj reči” upišite broj bita; najniži je 0. Ako je prazno, važi „Radi iznad vrednosti”. Za preračunavanje upišite „Pomnoži pre prikaza”; to menja samo šemu, ne i trendove, alarme i izveštaje. Kada promenite širinu ili visinu šeme (u svojstvima desno), sadržaj se sam centrira.

**Ugao i obrnut smer rada**: izaberite uređaj i desno, u „Rotacija”, kliknite ugao. Da bi šema bila uredna, postoje samo određeni uglovi: transporter stoji vodoravno, pod ±15° (isti nagib u celoj fabrici) ili uspravno, a ostali uređaji na 0°, ±90° ili 180°. Kod nagnutog transportera nosači ostaju uspravni. Raniji proizvoljni uglovi prikazuju se kao i do sada, kao dodatno dugme, i menjaju se tek kada kliknete drugi ugao. Kada izaberete više uređaja, „Isti ugao” ih okreće zajedno. Za transportere, pumpe, ventilatore i druge uređaje koji se okreću može se označiti „Obrnut smer rada”: menja se samo smer animacije, dok „Preslikaj” okreće izgled simbola levo-desno. To je podešavanje crteža i ne pokazuje stvarni smer na terenu.

**Uredan raspored (više stavki, poravnanje)**: držite Ctrl (ili Shift) i kliknite uređaje i cevi, ili uz Ctrl razvucite okvir po praznom (bira se ono što je celo unutar okvira). Kada su izabrane dve ili više, desno se pojavljuju: „Levo”, „Po sredini (vod.)”, „Desno”, „Gore”, „Po sredini (usp.)”, „Dole”; „Ravnomeran razmak” (bar 3 stavke); „Ista širina”, „Ista visina” (kao prva izabrana); veličina slova za sve; „Kopiraj”, „U prvi plan”, „U pozadinu”, „Obriši”. Prevucite bilo koju da pomerite sve; strelice pomeraju (uz Shift po 1 px). Ctrl+C / Ctrl+V kopira i lepi (i na drugu šemu), Ctrl+D duplira, Ctrl+A bira sve, „Poništi” vraća. Elementi uvezene podloge se ne pomeraju i ne ulaze u grupni izbor.

**Promenljive i prozor uređaja**: u izmeni šeme izaberite uređaj → „Izmeni promenljive” → „Dodaj promenljivu”: unesite naziv (npr. struja, snaga), povežite tačku, po potrebi jedinicu i decimale. Označene sa „Prikaži na šemi” vide se u maloj tabli pored uređaja (možete je prevući; pomera se sa uređajem), ostale samo u prozoru. Potvrdite pa „Sačuvaj”. Pri pregledu kliknite uređaj ili tablu: otvara se prozor sa svim promenljivim, svaka ima „Trendovi”; uz pravo izmene tu je i „Izmeni promenljive”. Prozor služi samo za pregled, ništa se ne upisuje u uređaj.

**Bunker sa gomilom rude**: simbol za bunker sa meračima nivoa. Postavite ga, izaberite „Izmeni promenljive”, za svaki merač dodajte promenljivu (najviše 12) i označite „Crtaj kao merač”; ako nisu ravnomerno raspoređeni, unesite „Položaj %” (sleva). Zatim unesite „Visina punog bunkera” i „Širina bunkera”, a ulaz rude prevucite levo-desno na mesto gde transporter istovara, ili unesite „Mesto ulaza rude”. Ulaz rude nema signal položaja: kada se transporter pomeri, promenite ga ovde; pri običnom gledanju ne može da se prevlači. Izmerene visine su samo tačke; površina glatko prolazi kroz njih, a ostalo i vrh ispod ulaza rude su procena, samo za ilustraciju. Deo merača bez podataka je šrafiran. Povežite signal rada transportera da biste videli rudu koja pada dok radi.

**Postojeći okviri sa vrednostima**: u izmeni, kada ništa nije izabrano, desno kliknite „Rasporedi okvire po uređajima…”. Predlog je po udaljenosti; proverite svaki red („Ostavi kako jeste” za one koje ne menjate) pa „Primeni”. Pre izmene se preuzima kopija šeme; pre čuvanja „Poništi” vraća.

**Dodavanje simbola (biblioteka, bez ažuriranja sistema)**: pri izmeni šeme kliknite gore levo „Biblioteka: dodaj simbol”, ili „Upravljanje šemama → Biblioteka simbola”.
- **Novi simbol od slike**: kliknite „Izaberi slike”, može više odjednom. Zelena slika znači rad, crvena kvar; ako je pogrešno, kliknite polje i izaberite ponovo. Upišite naziv, označite da li ima signal rada i nivo, pogledajte prikaz desno i kliknite „Sačuvaj”. Za nivo prevucite preko slike da označite gde se crta. Ako postoji samo jedna slika, stanje pokazuje okvir u boji.
- **Uvezi datoteku simbola**: gotova `.wincc-part.json` datoteka sa pokretnim delovima. Ako simbol već postoji i drugačiji je, sistem prvo pita da li da ga zameni.
- Dodati simboli su na vrhu liste i koriste se kao ugrađeni. Izmena simbola menja sve šeme; grešku vraća „Ranije verzije → Vrati ovu verziju”. Simbol u upotrebi ne može da se obriše, ali može da se isključi.

**Uvoz datoteka šema** (uz pravo izmene i uvoza, na računaru):
1. Kliknite „Uvezi datoteke šema” i odjednom izaberite sve `.wincc.json` datoteke, ili ih prevucite na šemu.
2. Tabela prikazuje naziv, broj uređaja i signale. Ako šema sa istim nazivom već postoji, ponuđeno je „Zameni”; možete izabrati i „Nova šema” ili „Preskoči”.
3. Kliknite „Uvezi”. Pre zamene se preuzima rezervna kopija starih šema.
4. Tačke koje nedostaju sistem još nije primio od kolektora. Dodajte ih u kolektor prema listi; povezaće se same kad podaci stignu, bez ponovnog uvoza. Do tada uređaj prikazuje „Nema podataka”.

Ako je izabrana pogrešna datoteka (knjiga šifara, izvoz iz WinCC-a, datoteka sa šiframa), u tom redu piše šta je i šta treba uraditi.

**Automatski prevod natpisa**: kad uvezete, nacrtate ili sačuvate šemu, sistem u pozadini prevodi njen naziv i natpise na druga dva jezika. Prevod se vidi za nekoliko minuta, ništa ne treba da kliknete. Pogrešan prevod ispravite u „Upravljanje šemama → Prevod natpisa” dugmetom „Izmeni”; menja se na svim šemama sa istim natpisom i automatski prevod ga više ne menja. Za stavke „Neuspelo” kliknite „Ponovi neuspele” ili upišite prevod. Ako pri izmeni šeme sami upišete više jezika, prikazuje se ono što ste upisali. Natpisi unutar uvezenog HTML-a ili slike se ne prevode.

**Provera na terenu** (uz pravo izmene, radi i na telefonu): kliknite „Provera na terenu”. Uz svaki uređaj sa signalom rada, kvara ili nivoa stoji oznaka: ? nije provereno, ✓ slaže se, ✗ ne slaže se, ! signal je menjan posle provere. „Sledeći” vodi od uređaja do uređaja. Ako je stanje isto kao u pogonu kliknite „Slaže se”, inače „Ne slaže se” i upišite napomenu. Bez podataka „Slaže se” nije dostupno. „Preuzmi zapisnik provere” (potrebno je pravo „MPP MES: izvoz”) daje tabelu za onoga ko ispravlja šemu.

**Upravljanje šemama**: redosled, naziv, izvoz jedne šeme i brisanje (prvo se preuzima kopija). „Rezervna kopija svih” čuva sve u jednoj datoteci, koja se vraća preko „Uvezi datoteke šema”. Ovde su i „Nova šema” i „Uvezi HTML / sliku”.

**Paneli podataka i dugme za parametre**: šema koja ima samo vrednosti, bez crteža, zove se panel podataka. Izaberite je u padajućoj listi šema, pod „Paneli podataka”; vrednosti su složene po karticama i grupama. Plava tačka i 1 = signal je 1, siva tačka i 0 = signal je 0, „—” = nema podataka. Da se panel otvara sa šeme: „Izmeni šemu” → levo „Dugme za parametre” → prevucite ga pored uređaja → desno izaberite „Koji panel otvara” → sačuvajte. Ako u panelu ima alarma ili kvara, na dugmetu stoji „!”. Da panel ne bude na listi šema: otvorite ga i kliknite „Sakrij”, ili kliknite „Sakrij” u njegovom redu u „Upravljanje šemama”; i dalje se otvara dugmetom za parametre, preko „Nađi uređaj” i „Upravljanje šemama”. „Otkrij” ga vraća na listu. Za drugu veb-stranicu: otvorite panel, kliknite „Ugradi drugde” i kopirajte adresu ili kod. Korisnik mora biti prijavljen i imati pravo pregleda MPP MES.

**Uvoz gotove slike**: kliknite „Upravljanje šemama → Uvezi HTML / sliku” i izaberite HTML, SVG ili sliku; čuva se kao nova šema. Kliknite tekst ili oblik na podlozi i desno izaberite signal: vrednost zamenjuje tekst, a rad i kvar menjaju boju. Ako je izabran premali deo, kliknite „Izaberi grupu oko njega”. Skripte i spoljne slike se uklanjaju; ako nešto nedostaje, sačuvajte stranicu iz pregledača kao jednu datoteku pa je uvezite. WinCC datoteke (.pdl) ne mogu da se otvore: uvezite snimak ekrana, pa sleva dodajte „Vrednost” i uređaje.

**Alarmi**: u „Listi” kliknite „Izmeni”, unesite donju i gornju granicu, za svaku „duže od … s”, i označite „Alarm van granica”. Na primer, donja granica 20 i 10 s znači: alarm kad je vrednost ispod 20 punih 10 sekundi. Kad se vrednost vrati, vreme kreće ispočetka; 0 = odmah. Žuto u listi znači da je granica upravo pređena, crveno da je alarm potvrđen.

**Alarmi u više Feishu grupa** (administrator): „Podešavanja → Dodatni Feishu botovi → Dodaj bota”, unesite adresu prilagođenog bota iz Feishu grupe, izaberite šta prima (van granica, prekid veze, disk skoro pun) i izvore, pa kliknite „Pošalji probu”.

**Izveštaji u Feishu**: „Izveštaji → Novi izveštaj”, izaberite svaku smenu / dnevno / nedeljno / mesečno, vreme, jezik i tačke. „Pregled” prikazuje poslednji period, „Pošalji sada” šalje odmah. Feishu bot jednom podešava administrator.

Pregled i Feishu prikazuju procenat primljenih uzoraka i procenat važećih uzoraka za svaku tačku. Oba se računaju u odnosu na očekivani broj uzoraka. Uzorci lošeg kvaliteta računaju se samo kao primljeni. Važeće nule ulaze u statistiku. Ako je procenat važećih uzoraka ispod privremenog praga od 80% ili nema očekivanih uzoraka, prikazuje se „Nedovoljno podataka, procena je odložena”. Nedostatak uzoraka ne znači kvar opreme. Ostale tačke se procenjuju kao i obično.

**Prvo podešavanje (administrator)**:
1. „Podešavanja → Dodaj izvor”, unesite naziv i IP kolektora, označite „Uključeno” i kliknite „Sačuvaj”.
2. Kliknite „Napravi ključ” i unesite ga u program na kolektoru. Ključ se prikazuje samo jednom.
3. Na kolektoru instalirajte program (64-bitni, OPC DA i OPC UA, pokreće se sa Windowsom). Koraci su u `collector/README.md`. Ako kolektor ne može da čita WinCC, podatke može da čita operaterska stanica, a kolektor ih samo prosleđuje; i to je tamo opisano.
4. Kad gore desno piše „Na vezi”, u „Listi” upišite nazive, jedinice i granice tačaka.

**Kad podaci ne stižu**: u „Podešavanjima” ispod svakog izvora piše razlog, na primer pogrešan ključ, stara verzija kolektora ili nijedan paket sa te IP adrese. Postupite po uputstvu.

**Brisanje izvora**: u „Podešavanjima” kliknite „Obriši” u tom redu, pa „Sačuvaj”. Raniji podaci i nazivi ostaju. Za ponovno korišćenje izaberite „Dodaj izvor → Vrati” i napravite novi ključ. Kolektor i posle brisanja šalje, zato ga isključite i na njemu.

Rok čuvanja podataka može da se menja; kraći rok briše starije podatke. Izgubljene pakete, prekid od nekoliko minuta i ažuriranje servera kolektor sam nadoknađuje. Posle dužeg prekida na kolektoru izaberite period i ponovo ga pošaljite.

## 11. Administratori

Otvorite meni „Upravljanje".

### 11.1 Spisak radnika
Otvorite „Ljudi i raspored" → „Radnici".

- **Dodirnite polje da ga direktno promenite**, kao u tabeli. Za čuvanje pritisnite Enter ili kliknite van polja. Na računaru možete i strelicama: Enter počinje izmenu, a Tab čuva i prelazi na sledeće polje. Za ulogu i status prvo pritisnite Enter da uđete u polje.
- Pomoću „Dodaj red" dodajte osobu. Novi radnici **automatski dobijaju nalog**:
  - Uloge sa ličnim nalogom prijavljuju se podrazumevanom lozinkom.
  - Za naloge rukovodstva korisničko ime je broj radnika.
- „Otvori naloge onima bez naloga" jednom radnjom otvara naloge svima iz spiska koji ih još nemaju.
- Pomoću „Dodaj kolonu" dodajte prilagođene kolone (na primer, telefon ili sertifikat). Možete da ih preimenujete ili obrišete.
- „Uvezi Excel" / „Izvezi Excel". Redovi se povezuju po broju radnika. Prvo proverite, pa potvrdite. Osobe kojih nema u tabeli ostaju u spisku. Nepoznata zaglavlja automatski postaju nove kolone. Kada osobu označite kao neaktivnu, isključuje se i njen nalog; kada je ponovo aktivirate, nalog uključite posebno.
- Dugmad u svakom redu:
  - „Slika": poslata slika se automatski iseče u kvadrat.
  - „Nalog": otvorite nalog, resetujte lozinku, isključite ili otključajte nalog. Osim administratora sistema, dugme nemate za osobu koja ima veća prava od vas.
  - „Dugoročni raspored": podesite lični ciklus ili promenite ekipu.
  - **„Obriši"** (crveno i poslednje): sa nalogom briše samo osobu **čiji zapis nikada nije korišćen**, na primer greškom upisanu ili probnu osobu. Ako postoje zadaci, prisustvo, prekovremeni rad, prijave ili zapisi o radnjama, sistem pokazuje gde je zapis korišćen. Isključite „Aktivan" da sačuvate stare zapise.
- U koloni „Uloga" izaberite „Šef smene", „Zamenik šefa", „Član ekipe" ili prilagođenu ulogu.
- **„Rezultat testa"**: kolona pored imena prikazuje rezultat, na primer „85% (17/20)", i da li je test položen.
  - U listi „Rezultat testa" iznad tabele izaberite koji test se prikazuje; na početku je to poslednji završen test. „Bez rezultata" sklanja kolonu. Izbor važi samo za vas i pamti se na ovom uređaju.
  - U listi su samo završeni testovi koji nisu sakriveni. „—" znači da osobi test nije dodeljen; „Čeka proveru" znači da neke odgovore još treba proveriti.
  - Ko sastavlja ili proverava testove može da klikne na rezultat i vidi odgovore i komentar.
  - Ko vidi kolonu određuje pravo „Rezultati testova u spisku radnika"; vidi [11.2](#112-uloge-i-prava).

### 11.2 Uloge i prava
Otvorite „Upravljanje" → „Nalozi i prava" → „Uloge i prava".

Podešava se jedna po jedna uloga, isto na telefonu i na računaru.

1. Izaberite ulogu: na računaru levo, na telefonu u listi pri vrhu.
2. Prava su u 10 grupa (Zadaci, Projekti i obilasci, Oprema, Rezervni delovi, Prisustvo i raspored, Ljudi i ekipe, Obuka i testovi, AI, Topologija, MPP MES). Kliknite na grupu da je otvorite. Broj desno pokazuje koliko je prava dozvoljeno.
3. Prava možete da podesite na tri načina:
   - **„Brzo"**: uobičajeni nivoi za grupu, na primer „Samo pregled", „Održavanje" i „Sve" za opremu.
   - **Izbor obima** za svako pravo.
   - **„Kopiraj iz druge uloge"**: preuzmite sva prava druge uloge, pa ih prilagodite.
4. Dole kliknite **„Pregledaj i sačuvaj"**, proverite spisak izmena i kliknite „Sačuvaj". Do tada ništa ne važi; „Poništi" vraća sve izmene. Ako nedostaje povezano pravo, na primer potvrda izdavanja bez pregleda zaliha, ovde se pojavljuje upozorenje.

Obimi:
  - **„ne"**.
  - **„samo svoje"**: zadaci koje osoba vodi ili u kojima učestvuje i slike koje je poslala.
  - **„svoja ekipa"**: obuhvata i ekipe koje se tog dana prikazuju zajedno.
  - **„svoj pogon"**: sve ekipe u pogonu osobe.
  - **„cela fabrika"**: svi pogoni. Osoba sa pravom „Pregled zadataka" u tom obimu, na primer direktor fabrike, može da menja pogone u gornjoj traci.

- Koristite „Pretraga prava" ili označite „Samo dozvoljeno" da skratite spisak.
- **„Naziv i podešavanja"**: naziv uloge, način prijave („Nalog za rukovodstvo (korisničko ime + lozinka)" / „Lični nalog (slika + lična lozinka)") i „Posebno na početnoj", za prikaz uloge odvojeno na vrhu pregleda radnika u smeni. Uloge koje ste sami napravili ovde se i brišu.
- **„Ko koristi ulogu"** (samo kad ima više pogona, takođe u „Naziv i podešavanja"): „Ugrađena (cela fabrika)" mogu da izaberu svi pogoni, a izmena prava važi za celu fabriku; ulogu „Samo …" drugi pogoni nemaju na svom spisku i ne mogu da izaberu (kod pozajmljenih radnika naziv uloge se i dalje vidi). Uloge su levo podeljene u te dve grupe. Ako ulogu koriste i ljudi iz drugih pogona, prvo im promenite ulogu. „Član ekipe" uvek važi za celu fabriku.
- **„Nova uloga"**: unesite naziv i izaberite početna prava (najmanja ili kopija postojeće uloge). Kad ima više pogona, nova uloga je na početku samo za trenutni pogon; možete da izaberete i „Ugrađena (cela fabrika)". Zatim ulogu dodelite ljudima u „Radnici".
- Na računaru **„Poređenje uloga"** prikazuje sve uloge u jednoj tabeli; označite „Samo razlike" da vidite po čemu se razlikuju. Tabela je samo za pregled.
- Ako piše da je neko upravo izmenio ulogu, strana već prikazuje najnovije podatke; unesite izmene ponovo. Ako piše da je strana zastarela, osvežite je.
- Administrator sistema nema ograničenja. Ugrađena uloga „Upravnik pogona" može da upravlja gotovo svim u svom pogonu, uključujući spisak radnika i ekipe. Vidi [12.3](#123-administratori-pogona).
- **Rezultati testova u spisku radnika**: „ne" / „svoja ekipa" / „svoj pogon". Na početku ih vide samo administrator sistema i upravnik pogona; da bi ih video šef smene, izaberite „svoja ekipa". Vidi se samo rezultat, bez pitanja i odgovora.
- Spisak radnika ima četiri odvojena prava: podaci, dodela uloga, nalozi i lični stalni raspored. Mogu se dati različitim ljudima.

### 11.3 Nalozi
Otvorite „Upravljanje" → „Nalozi i prava" → „Nalozi". Ovde su svi nalozi za prijavu. Ovde se prave nalozi **administratora sistema**. Ostali se otvaraju u spisku radnika. Pod „Nalog" menjate korisničko ime i lozinku (isti prozor kao u spisku radnika); nalog možete i da otključate ili isključite. Pomoću „Poveži drugačije" povežite nalog sa pravom osobom iz spiska. Na primer, povežite stari nalog šefa smene kao što je t1_leader1 sa stvarnom osobom. Korisničko ime, lozinka i prethodni zapisi ostaju isti. Ako nalog, koji je toj osobi automatski otvoren kada je postala šef smene, nikada nije korišćen za prijavu, automatski se briše. Zatim u spisku obrišite ili isključite stari unos (osobu istog imena kao nalog). Administratorski nalog bez prethodnih prijava možete da **obrišete**. Nalog osobe iz spiska briše se zajedno sa osobom u spisku.

Ako se pored naslova pojavi „**Otišli, a nalog radi**", označite to polje, proverite osobe i isključite njihove naloge (ranije uvoz iz Excel-a nije isključivao nalog).

Kad ima više pogona, prvo se vide nalozi trenutnog pogona; u listi gore desno izaberite drugi pogon ili „Svi pogoni". Nalozi administratora sistema se uvek vide.

### 11.4 Podešavanja
- **„Naziv sistema".** Prikazuje se u gornjoj traci, na strani za prijavu, na kartici pregledača i kao naziv aplikacije instalirane na radnu površinu računara ili početni ekran telefona. Kada je naziv MICA, kartica pregledača i naslov prozora aplikacije prikazuju puni naziv i slogan na jeziku interfejsa. Već instaliranu aplikaciju pregledač obično sam ažurira (novi naziv i ikona) u roku od nekoliko dana, ponekad uz potvrdu; ako se to ne desi, deinstalirajte je i instalirajte ponovo. Unesite naziv na jednom jeziku i sistem će ga automatski prevesti.
- Nazivi i sakrivanje stavki gornjeg menija: „Upravljanje" → „Podešavanje menija", vidite odeljak 12.3.
- **„Podešavanje upozorenja".** Podesite „Nezavršeno duže od (sati)" i „Nezavršeno posle broja predaja".
- **„Podrazumevana lozinka za nove radnike"** (najmanje 6 znakova). Pre puštanja u rad promenite `123456`. „Prikaži podrazumevanu lozinku na stranici za prijavu" olakšava prvu prijavu novim radnicima. Lozinku može videti svako na fabričkoj mreži. Isključite prikaz kad svi promene lozinku.
- **„AI servis".** Podesite „Adresa servisa", „API ključ" (vide se samo poslednja 4 znaka), „Osnovni model" i „Model za analizu". U delu „Model i razmišljanje po funkciji" za svaku funkciju možete izabrati model i uključiti „Razmišljanje": prazan model znači podrazumevani; sa razmišljanjem odgovor može biti tačniji, ali je sporiji i skuplji, pa za prevod neka ostane isključeno. Prvo kliknite „Testiraj vezu" (testiraju se svi modeli koji se koriste), pa „Sačuvaj".
- **„Adresa pristupa (IP servera)".** Ovo menja samo adresu sistema, ne i IP računara (Windows). Ako se promeni IP servera, promenite ga ovde. Posle „Sačuvaj i primeni" sačekajte oko 10 sekundi i otvorite novu adresu. Na telefonu ne morate ponovo instalirati sertifikat. Ako IP računara još nije promenjen, prvo unesite obe adrese: „stara adresa, nova adresa". Ako je IP već promenjen i stara adresa ne radi, otvorite `http://127.0.0.1:8000` na serverskom računaru i tamo ga promenite. Vidi vodič za instalaciju 9.4.
- **„Ažuriranje sistema".** Kliknite „Proveri ažuriranja" da vidite da li postoji nova verzija i šta je promenjeno. Zatim kliknite „Ažuriraj…", upišite svoju administratorsku lozinku i kliknite „Pokreni ažuriranje"; ne morate da idete do servera. Tokom preuzimanja i pripreme sistem radi normalno, zatim ne radi nekoliko minuta, a na kraju se stranica sama osvežava. Pre ažuriranja se automatski pravi kopija, a ako ažuriranje ne uspe, vraća se prethodna verzija. Izbegavajte vreme primopredaje smene. Server mora imati internet; radi samo na Windows serveru. Dugme „Istorija ažuriranja" pokazuje kada je i ko pokrenuo svako ažuriranje i šta je promenjeno (opisi su na kineskom); zapisi se trajno čuvaju, i za ažuriranja pokrenuta skriptom na serveru. Ako spisak izmena nije preuzet, kliknite „Preuzmi ponovo". Ako je repozitorijum programa privatan, prvo kliknite „Podesi token…" i unesite GitHub token samo za čitanje; kada se bliži istek, ovde se pojavljuje upozorenje – zamenite ga na vreme. Vidi vodič za instalaciju 9.3.
- **„Feishu botovi".** Ovde se vodi računa o svim botovima za Feishu grupe, najviše 10 (postojeći „Zajednički bot" se ne računa).
  - Kliknite „Dodaj bota", unesite naziv i adresu prilagođenog bota iz Feishu grupe, označite izveštaje i alarme koje ta grupa prima, sačuvajte, pa kliknite „Pošalji probu". Ista poruka može ići u više grupa.
  - Ispod svakog bota piše „Poslednje slanje", sa vremenom i rezultatom. Ako privremeno ne želite poruke, kliknite „Isključi"; podešavanja ostaju.
  - „Slanje još nije uključeno" znači da sam izveštaj nije uključen; WinCC izveštaji se uključuju u odeljku „Izveštaji".
- **„Skladište i rezervne kopije".**
  - „Lokacija kopije" (preporučuje se drugi disk).
  - **„Druga kopija (nije obavezno)".** Koristite USB memoriju, deljenu lokaciju u lokalnoj mreži ili folder za sinhronizaciju servisa u oblaku kao što su OneDrive, Nutstore ili Baidu Netdisk. Program za sinhronizaciju automatski šalje kopiju u oblak.
  - Proverite rezultat poslednje kopije ili koristite „Napravi kopiju sada".
  - **„Vraćanje iz kopije".** Izaberite kopiju prema vremenu i dodirnite „Vrati…". Za potvrdu upišite svoju administratorsku lozinku i „VRATI". Sistem se zaustavi na nekoliko minuta pa se sam osveži. Vraćanje **zamenjuje celu trenutnu bazu i sve slike** kopijom. Unosi napravljeni posle te kopije se gube. Sistem **automatski pravi kopiju trenutnih podataka pre vraćanja**. Ako ste izabrali pogrešnu kopiju, vratite tu novu kopiju. Vraćanje važi za ceo sistem u određenom trenutku. Pojedinačni zapisi se ne mogu vratiti. Radi samo na Windows serveru. Ako se sistem ne otvara, na serveru pokrenite `restore.ps1` (vidi vodič za instalaciju 10.3).
  - **„Jezik upozorenja na serveru".** Izaberite kineski, srpski ili engleski za iskačuće poruke nadzornog programa i dnevnik događaja na serveru. Jezik je namenjen osobi koja nadzire server i nezavisan je od jezika strane.
  - **„Arhiviranje originalnih slika".** Originalne slike starije od N meseci automatski se premeštaju na drugi disk. I dalje se prikazuju u sistemu.

  Sistem automatski pravi rezervnu kopiju svakog dana u 03:40. Jednom nedeljno proverite da li je poslednja kopija uspela.

- **Upozorenja.** Ako kopiranje ne uspe, ako više od jednog dana nema uspešne kopije ili ako disk ima manje od 5 GB ili 10% slobodnog prostora, administratori vide **crveno upozorenje na vrhu početne strane**. Ako se servis zaustavi, strana se ne otvara. Nadzorni program ga proverava na svakih 5 minuta. Ako je stao, automatski ga pokreće i prikazuje poruku na serverskom računaru (vidi vodič za instalaciju 9.5).

**Kartice popravke**: „AI sam sastavlja karticu kad se zadatak završi” je na početku uključeno. Ako isključite, nove kartice se ne sastavljaju, a postojeće i dalje mogu da se gledaju i potvrđuju. Zadaci završeni dok je isključeno ne dopunjuju se kasnije.

### 11.5 Rečnik
Rečnik sadrži stručne izraze kao što su kuglični mlin, flotaciona mašina i transportna traka na sva tri jezika. Za prevod se koriste izrazi iz rečnika. Unose možete da dodate, izmenite ili obrišete. Koristite „Uvezi CSV" ili „Izvezi CSV" da ih kolege iz Srbije provere. Za zadatke čiji prevod nije uspeo upotrebite „Ponovi neuspešne".

**Tabela prevoda** (druga kartica na istoj stranici): prevodi natpisa na šemama, naziva opreme i izraza sa crteža. Isti tekst se prevodi samo jednom. Pogrešan prevod ispravite dugmetom „Izmeni”; automatski prevod ga više ne menja. Šeme se menjaju pri sledećem otvaranju; već sačuvane nazive menjate kod same opreme, a crteži koriste novi prevod tek posle ponovnog prevođenja.

### 11.6 Evidencija izmena
Ovde se beleži svaka izmena, prijava, predaja i izvoz u obliku „ko je uradio šta i na kom zapisu: staro → novo". Pretražujte po nalogu, vrsti ili datumu, kao i po šifri ili nazivu rezervnog dela / dela opreme. Kliknite na zapis da vidite koja su polja izmenjena. Zapisi se ne mogu menjati ni brisati.

### 11.7 Izvoz u Excel
Na listi zadataka ili strani za prisustvo izaberite „Izvoz u Excel". Izaberite „Period", „Ekipa", „Radnik" i „Jezik tabele". Izvoz sadrži ove listove:
- Detalji zadataka.
- Opterećenje po osobi (sati rada i prekovremeni rad).
- Prisustvo.
- Dnevnik smene.
- Provera opreme (jedan red za svaku opremu svakog zadatka: rezultat provere, deo, kategorija kvara).

Ako je na zadatku radilo više ljudi, svakom se računa vreme kada je učestvovao: bez posebnog vremena cela etapa, sa posebnim vremenom samo njegovi periodi (vidi „Vreme po osobi” kod predaje). Ako je ista osoba radila na više zadataka istovremeno, vreme koje se preklapa ulazi u njen zbir samo jednom (npr. dva zadatka od 8:00 do 10:00 = ukupno 2 sata).

### 11.8 Obuka i testovi: baza pitanja
„Upravljanje” → „Obuka i testovi” (na telefonu pod „Još”). Vide je administrator sistema, upravnik pogona i osobe čija uloga ima pravo „Baza pitanja i odgovori”. Svaki pogon ima svoju bazu. U njoj su i odgovori, pa **to pravo nemojte davati ljudima koji polažu test**. Sastavljanje testova i rezultati su opisani u 11.9, a polaganje u 5.6.

**Uvoz pitanja**
1. Kliknite „Uvoz” → „Izaberi Excel” → „Proveri”. Slike se učitavaju zajedno.
2. Pogledajte rezultat: crvene greške prvo ispravite u Excelu; žuta upozorenja ne sprečavaju uvoz.
3. Pitanja se upisuju tek kad kliknete „Potvrdi uvoz”. Ponovni uvoz iste šifre menja postojeće pitanje, ne pravi novo.

**Provera odgovora**
- Novo pitanje je „Za proveru”. Otvorite ga, pogledajte tekst, sliku i zeleno označen odgovor, označite „Provereni jezici” i kliknite „Provereno, ispravno”. Automatski se otvara sledeće pitanje.
- **Više pitanja odjednom**: označite polja ispred pitanja (polje u zaglavlju bira celu stranu, a „Izaberi svih N” sva pitanja po trenutnom filteru), kliknite „Potvrdi izabrana”, izaberite proverene jezike i potvrdite. Pitanja bez odgovora se preskaču i ispisuju se njihove šifre; pitanja kod kojih su sve opcije tačne morate posebno da označite. Prvo se uverite da je neko pregledao odgovore.
- Možete i da kliknete „Izvoz u Excel”, u polje „Checked” upišete proverene jezike (npr. `EN;SR`) i ponovo uvezete. Kao osoba koja je proverila upisuje se onaj ko uvozi.
- Kad su sve opcije tačne, pojavljuje se upozorenje i zadržavanje pitanja mora da se potvrdi; u Excelu dodajte i `ALL`.
- Posle izmene pitanja, odgovora ili slike potrebna je nova provera.
- Nepotrebno pitanje isključite dugmetom „Isključi”; ne briše se.

### 11.9 Obuka i testovi: sastavljanje i dodela testova
„Upravljanje” → „Obuka i testovi” → „Testovi”. Vide je administrator sistema, upravnik pogona i osobe čija uloga ima pravo „Sastavljanje i dodela testova, rezultati”. Ko nema pravo na bazu pitanja, ne vidi odgovore.

1. Kliknite „Novi test” i unesite naziv, početak (prazno = odmah po objavljivanju), rok, vreme i prolaz.
   - „Posle testa prikaži tačne odgovore i objašnjenja”: ako je isključeno, kandidat vidi u kojim pitanjima je pogrešio, ali ne i tačne odgovore. Može se promeniti preko „Otvori” i posle objavljivanja i posle testa.
2. Pitanja: „Nasumičan izbor” dodaje po oblasti, vrsti, težini i broju, i može više puta; „Izaberi pitanja” je za ručni izbor. Mogu se izabrati samo proverena pitanja. Nepotrebno pitanje sklonite sa „Ukloni”. Pitanja se sama ređaju: jedan odgovor, tačno/netačno, više odgovora, dopuna; „Gore” pomera samo unutar iste vrste.
   - „Izmešaj pitanja” (isključeno na početku): za svakog kandidata pitanja se nasumično raspoređuju, ali samo unutar iste vrste.
   - „Izmešaj ponuđene odgovore” (uključeno na početku): za svakog kandidata odgovori se nasumično raspoređuju. Isključite ako postoje odgovori kao „Sve navedeno” ili „A i B”; odgovori su prikazani ispod svakog pitanja.
   - Posle objavljivanja ova dva podešavanja ne mogu da se promene.
3. Ko polaže: označite celu ekipu ili pojedinačne ljude. Ko može da vidi pitanja ili nema nalog, ne može da se izabere.
4. „Sačuvaj nacrt” za kasnije ili „Objavi”. **Posle objavljivanja pitanja, vreme i spisak su zaključani**, a kandidati vide obaveštenje na početnoj strani.
5. Posle objavljivanja „Otvori” prikazuje tok za svakog čoveka. Možete „Dodaj ljude”, „Povuci” nekoga ko nije počeo ili „Završi ranije”.
6. Test koji ne želite na spisku (i nacrt) sklonite sa „Sakrij”. Da ga vratite, uključite „Prikaži sakrivene” i kliknite „Vrati”.
   - Test se samo sklanja sa spiska „Testovi” i ne briše se: kandidati i dalje vide svoje rezultate, a uz „Prikaži sakrivene” rezultati mogu da se pregledaju i izvezu kao i pre.
   - Test koji nije završen ne može da se sakrije: prvo „Završi ranije” ili sačekajte rok.
   - Ako neki odgovori čekaju proveru, pojavljuje se upozorenje; za sakriven test na spisku više nema podsetnika.

- Jezici testa su oni na kojima su proverena sva pitanja; vide se pri izmeni.
- Svi imaju ista pitanja. Kad je mešanje uključeno, brojevi pitanja ili slova A, B, C, D mogu da se razlikuju od tuđih. Redosled se određuje na početku testa i ne menja se ako kandidat izađe i vrati se.
- „Pitanja” i „Pregled” prikazuju brojeve i slova iz testa; kandidat u svojim rezultatima vidi iste brojeve pitanja i slova odgovora kao na svom testu. Zato u komentaru navedite sadržaj pitanja, a ne broj.
- Ko ne preda na vreme, test se predaje automatski; ko ne počne do roka, vodi se da nije polagao.

**Rezultati, provera i komentari** (posle objavljivanja kliknite „Otvori”)
- „Tok” prikazuje bodove i da li je test položen; „Pregled” otvara odgovore i komentar. „Izvoz u Excel” daje rezultate, bodove po oblastima i tačnost po pitanju.
- „Provera”: dopune koje program nije mogao da oceni, bez imena. Kliknite „Tačno” ili „Netačno”; ocena važi za sve koji su isto napisali i može da se promeni.
- Kad ima mnogo različitih odgovora, prvo kliknite „Pitaj AI”: za svaki odgovor dobijate predlog i razlog. Ako se slažete, kliknite „Prihvati predloge AI”; gde AI nije siguran, ocenjujete sami. **AI samo predlaže, boduje se tek kad vi potvrdite.**
- „Pitanja”: tačnost po pitanju. Ako je tačan odgovor pogrešno unet, kliknite „Ispravi odgovor”, ispravite ga ili poništite pitanje i upišite razlog; bodovi se odmah preračunaju za sve. Odgovor u bazi pitanja menja se posebno.
- Komentar prvo piše program, a nekoliko minuta posle završetka testa zameni ga AI komentar. „Izmeni komentar” služi za ispravku; dovoljno je izmeniti jedan jezik. Kad se rezultat promeni, AI komentar zastareva; kliknite „Ponovi AI komentare”.
- Za ovo je potrebno pravo „Provera, ispravka odgovora i komentara”, koje na početku imaju samo administrator sistema i upravnik pogona. Administrator sistema može da isključi „AI komentari i predlozi” iznad spiska testova.

### 11.10 Povratne informacije (administratori sistema)
„Upravljanje → Povratne informacije” prikazuje sve probleme i predloge, ko ih je poslao, sa koje strane i slike. Kliknite „Obradi” da promenite status („Novo” / „U obradi” / „Rešeno” / „Odbijeno”) i napišete odgovor; pošiljalac ga vidi pod „Moje poruke”. Sistem ne obaveštava o novim porukama, pa povremeno otvorite ovu stranu.

## 12. Više pogona (za celu fabriku)

Cela fabrika koristi jedan sistem. Svaki pogon, na primer elektroodržavanje, priprema rude ili mašinsko održavanje, koristi ga kao svoj sistem. Pogoni mogu da predaju zadatke i pozajmljuju radnike jedni drugima.

**MICA početna**: ko vidi celu fabriku (administrator, ko može da menja pogon ili vidi pregled poslovanja) posle prijave dolazi na „Pregled poslovanja / Rudnik / Flotacija / Prodaja”; naziv gore levo vraća na tu stranu. „Flotacija” prikazuje pogone, a u pogonu se bira ekipa. Nazivi pogona i pripadnost ekipa menjaju se u „Sistemska podešavanja”. Ostali posle prijave ulaze pravo na svoju stranu. Dnevni podaci o proizvodnji su još u izradi.

Funkcije na nivou preduzeća su gore u „Upravljanje sistemom”: celine preduzeća, sistemska podešavanja, nalozi i prava, rečnik, evidencija izmena, povratne informacije. Poslednjih pet se otvara i sa dna menija „Upravljanje” na strani grupe (na telefonu „Još”); nazad se ide dugmetom „← Nazad: …”.

Upravljanje po nivoima: administrator sistema određuje administratore celine i pogona na njihovim stranicama (samo nalozi sa lozinkom). Administrator celine na stranici celine otvara „Upravljanje celinom” (pogoni i grupe), administrator pogona na stranici pogona „Upravljanje pogonom” (grupe). Administrator grupe u svojoj grupi otvara „Upravljanje → Uloge i prava” i podešava uloge te grupe, najviše sa pravima koja sam ima.

Spisak radnika ima četiri nivoa: administrator sistema u „Upravljanje sistemom → Spisak radnika” vidi i uređuje sve; administratori celine i pogona u „Spisak radnika” na stranicama „Upravljanje celinom” i „Upravljanje pogonom” dodaju radnike, otvaraju naloge i dodeljuju uloge (najviše administrator grupe). Radnik može biti direktno u preduzeću, celini ili pogonu (nije u rasporedu ni zadacima) i prijavljuje se korisničkim imenom i lozinkom. Naloge administratora menja samo administrator sistema.

Administratori celine i pogona u grupama svoje celine imaju ista prava kao administrator grupe (zadaci, raspored, prisustvo i ostalo); grupa se menja preko naziva grupe u gornjem levom uglu.

Stalnu dugmad u gornjem redu i redu pogona (pregled poslovanja, upravljanje sistemom, MPP MES, cela flotacija) administrator sistema u „Upravljanje sistemom → Celine preduzeća”, kartica „Stalna dugmad”, preimenuje, sakriva i pomera („Upravljanje sistemom” se ne može sakriti).

Administrator sistema u „Sistemska podešavanja” dodaje, preimenuje i briše celine preduzeća i pogone, a redosled menja sa „Gore” i „Dole”. Celina sa pogonima i pogon sa ekipama ne mogu se obrisati; „Flotacija” uvek ostaje.

### 12.1 Upravljanje pogonima (administratori sistema)
Otvorite „Podešavanja" → „Pogoni". Dodajte pogon (unesite naziv na jednom jeziku i sistem će ga prevesti), preimenujte ga, isključite ili obrišite.
- Ako ima samo jedan pogon, nazivi i komande za pogone se ne prikazuju, kao ranije. Kad dodate drugi pogon, iznad prijave se pojavljuju naziv pogona i „Promeni pogon”.
- Postojeće ekipe, radnici i oprema ostaju u prvobitnom pogonu. Posle nadogradnje zove se „Podrazumevani pogon". Preimenujte ga u stvarni naziv.
- Isključeni pogoni se ne vide u pregledu. Možete obrisati samo prazan pogon (bez ekipa, radnika, opreme i slično), a bar jedan mora ostati aktivan. Za isključen pogon se redovni obilasci više ne pokreću i njegovim ekipama ne mogu da se dodele ni predaju zadaci; započeti zadaci mogu da se završe.
- **„Podrazumevana kategorija kvara"** (neobavezno): kategorija koja se unapred bira kad ljudi iz ovog pogona popunjavaju rezultat provere, na primer „Električni" za elektro pogon, „Mehanički" za mašinsku radionicu. Samo je predizbor i može se promeniti; prazno = bez predizbora.

### 12.2 Dodavanje ekipa i radnika novom pogonu
1. U gornjoj traci dodirnite naziv pogona i pređite na novi pogon. Administratori sistema mogu da menjaju pogone. U tom meniju je i „Pogoni fabrike".
2. Pod „Raspored" → „Ekipe" dodajte ekipe pogona (na primer, četiri glavne ekipe koje se smenjuju i dnevnu ekipu). Svaki pogon ima svoje glavne ekipe, redosled primopredaje i provere rasporeda.
3. Pod „Ljudi i raspored" → „Radnici" dodajte ljude. Novi ljudi pripadaju trenutnom pogonu. Odgovornoj osobi postavite ulogu „Upravnik pogona".

### 12.3 Administratori pogona
Ugrađena uloga „Upravnik pogona" ima prava obima „svoj pogon". Prijavljuje se nalogom za rukovodstvo.
- Može da upravlja svim zadacima, predajama, prisustvom, promenama smena, prekovremenim radom, projektima, obilascima, opremom i izvozom u svom pogonu. Može da koristi **„Radnici"** (dodavanje radnika, izmena podataka, promena ekipe, podešavanje uloga, otvaranje naloga, lični raspored, uvoz i izvoz) i **„Ekipe"**. Pri kreiranju zadatka može da izabere ekipu i dodeli ga bilo kome u pogonu.
- Ne može da upravlja drugim pogonima ni da dodeli ulogu obima „cela fabrika". Upravljanje pogonima, uloge i prava, nalozi, rečnik, podešavanja i evidencija radnji dostupni su administratoru sistema.
- Samo administrator sistema može da dodaje ili uklanja prilagođene kolone u spisku radnika.
- **„Podešavanje menija"** („Upravljanje" → „Podešavanje menija"): stavke gornjeg menija svog pogona mogu da se preimenuju, sakriju i ponovo prikažu. Drugi pogoni se ne menjaju.
  - „Izmeni" menja naziv. Unesite naziv na jednom jeziku, ostali se prevode automatski; sve prazno znači podrazumevani naziv.
  - „Sakrij" sklanja stavku iz menija; podaci ostaju. „Prikaži" je vraća u meni. „Početna" i „Upravljanje" mogu samo da se preimenuju.
  - „Prisustvo" i „Raspored" su kartice u „Ljudi i raspored" i mogu posebno da se preimenuju ili sakriju. Ako sakrijete ceo „Ljudi i raspored", ko ima pravo na spisak radnika i dalje ga otvara iz „Upravljanje" (šef smene iz gornjeg menija).
  - Drugi vide izmenu kad osveže stranicu. U „Uloge i prava" ostaju prvobitni nazivi.

### 12.4 Rad između pogona
- **Predaja drugom pogonu.** Pri predaji izaberite ekipu pod „Drugi pogoni". Pogon koji prima vidi zadatak na početnoj strani pod „Predato od prethodne smene". Na kartici piše odakle je stigao, na primer „← Elektroodržavanje · Smena 3". Posle predaje šef smene prvobitnog pogona ne vidi novi zadatak, osim ako u njemu učestvuje.
- **Pozajmljivanje radnika.** Na strani za prisustvo koristite „Grupno raspoređivanje" da ljude iz drugog pogona rasporedite kao zamenu za ekipu svog pogona. Pojavljuju se među radnicima na smeni u vašem pogonu i mogu da dobiju zadatke. Sati rada se računaju tim osobama.
- **Premeštaj u drugi pogon.** U spisku radnika prebacite osobu u ekipu drugog pogona. To radi administrator sistema ili osoba koja može da upravlja oba pogona. Ranije prisustvo se ne menja.

### 12.5 Pregled cele fabrike
- Administratori sistema i uloge sa pravom „Pregled zadataka" obima „cela fabrika" mogu da menjaju pogone u gornjoj traci. Vide početnu stranu, primopredaju, prisustvo i raspored svakog pogona. U „Uloge i prava" možete dodati takvu ulogu, na primer „Direktor fabrike".
- Ostali mogu da vide samo svoj pogon.
- Ljudi iz drugih pogona vide se samo po imenu i ekipi (zbog pozajmljivanja), bez broja radnika, dodatnih kolona, prisustva i istorije popravki opreme. Spisak opreme i dokumentaciju vide svi.
- Svaka kartica pregledača pamti svoj pogon, pa ne utiču jedna na drugu.
- Vreme smena, praznici, podrazumevana lozinka, upozorenja, rečnik i dodatne kolone u spisku radnika su zajednički: izmena važi za sve pogone, što piše i na tim stranama.

## 13. Kada nema mreže

Sistem radi i tamo gde ne dopire Wi-Fi ako ste ga već jednom otvorili dok ste imali vezu.

| Radnja | Šta se dešava bez mreže |
|---|---|
| Otvaranje sistema i pregled zadataka | Vide se podaci od poslednjeg povezivanja. Na vrhu strane piše „Van mreže: prikazani su podaci od MM-DD HH:mm; novi zadaci i slike se šalju kad mreža proradi". |
| Otvaranje detalja zadatka | Nezavršeni zadaci sa početne strane i spiska zadataka sačuvani su dok je bilo veze i mogu da se otvore. |
| Kreiranje zadatka (sa slikama) | Čuva se na telefonu. |
| Početak ili završetak zadatka | Čuva se na telefonu sa vremenom kada ste dodirnuli dugme. |
| Dodavanje slika na zadatak | Čuva se na telefonu. |
| Upis u dnevnik smene | Čuva se na telefonu. Smena se određuje prema vremenu upisa. |
| Predaja, odbacivanje, promena prisustva i slične radnje | Potrebna je veza. |

- I kada je veza slaba, unos se prvo čuva na telefonu. Na odgovor servera čeka se do oko 4 sekunde, a zatim možete da nastavite s radom dok slanje traje u pozadini. Ako server odbije unos, razlog je crveno označen pod „Čeka sinhronizaciju".
- Tokom prvog minuta posle neuspelog učitavanja, privremeno sačuvani podaci se odmah prikazuju, dok sistem u pozadini pokušava da se poveže. Po povratku veze podaci se osvežavaju, a otvoreni obrasci i uneti podaci ostaju sačuvani.
- Broj gore desno pod „Čeka sinhronizaciju" pokazuje koliko je stavki sačuvano na telefonu. Na kartici zadatka piše „⏳ čeka slanje".
- **Slanje počinje automatski kada se veza vrati.** Možete i da dodirnete „Čeka sinhronizaciju" → „Sinhronizuj".
- Ako je neko već promenio stanje istog zadatka dok niste imali vezu, njegova izmena ostaje, a sistem vas obaveštava.
- Odjava briše privremeno sačuvane strane sa telefona. **Ono što još nije poslato ostaje na telefonu** i šalje se kada se **ista osoba ponovo prijavi**. Ako više osoba deli telefon, sačekajte da broj uz „Čeka sinhronizaciju" dođe do nule, pa izaberite „Promeni osobu".
- Kad izaberete „Promeni osobu" ili odjavu, a nešto još nije poslato, sistem prvo pokuša da pošalje (čeka nekoliko sekundi). Ako ne uspe, piše „Neposlato: N": izaberite „Otkaži" da sačekate mrežu ili „Ipak se odjavi". I automatska odjava posle 30 minuta prvo pokuša slanje.
- Na stranici za prijavu, kod osobe koja ima neposlate zapise na ovom telefonu, u gornjem levom uglu slike stoji narandžasti broj. Ako ga vidite kod sebe, prijavite se i zapisi se šalju sami.

## 14. Česta pitanja

**Ne nalazite osobu pri kreiranju zadatka?**
Možete da birate sve ljude koji rade u toj smeni, iz bilo koje ekipe, uključujući one na pauzi za ručak. Ako je osoba slobodna, odsutna ili u drugoj smeni, prvo je rasporedite u ovu smenu preko „Prisustvo". Postavite „Prisutan", izaberite „Stvarna smena" i izaberite svoju ekipu pod „Za koju ekipu". Zatim napravite zadatak.

**I dalje piše „Prevodi se…"?**
Prevod obično traje nekoliko sekundi. Ako server ne može na internet ili postoji problem sa AI servisom, prvo se čuva original, a sistem pokušava ponovo na svaka 2 minuta. Ako se nastavi, zamolite administratora da proveri „Podešavanja" → „AI servis".

**Ne možete da dodirnete „Izmeni" na zadatku?**
Završene zadatke može da menja samo administrator. Predati i odbačeni zadaci se ne mogu menjati. Članovi mogu samo da započnu ili završe zadatke u kojima učestvuju.

**Na početnoj strani je pogrešna ekipa?**
U „Ljudi i raspored" → „Raspored" proverite da li za taj dan postoji promena smene ili podešen praznik. Administrator treba da proveri ciklus i „Prvi dan ciklusa" pod „Ekipe".

**Da li se radnik koji radi u dva dela, pre podne i posle podne, vidi u obe smene?**
Računa se smena sa najvećim preklapanjem (7–12 i 14–17 računaju se kao prva smena). Prisustvo i primopredaja vode se u prvoj. Tokom pauze piše „Pauza" i vreme povratka. Tada se ne računa da radi, ali može da dobije zadatak. Pošto radi i od 15–17, pojavljuje se i u pregledu sledeće, druge smene sa oznakom „do 17:00" i tamo se računa kao prisutan.

**Radnik ekipe bez stalnog rasporeda danas je raspoređen, ali ga nema na početnoj strani?**
Kad mu u „Prisustvo" odredite smenu ili mu podesite lični ciklus, ekipa se tog dana automatski računa u toj smeni i prikazuje zajedno sa drugim ekipama. U kalendaru piše „po radnicima". Ako tog dana ima „Promena smene ekipe", važi ta promena i ekipa se ne računa kao prisutna. Sam radnik ipak radi, prikazuje se uz glavnu ekipu te smene i može dobiti zadatak.

**Telefon javlja da veza nije bezbedna, ili „Lični nalog" kaže da nema veze sa serverom?**
Jednom instalirajte korenski sertifikat po uputstvu na `http://server/install` (na iPhone-u je to obavezno i treba ga uključiti u Podešavanja → Opšte → Informacije → Podešavanja pouzdanosti sertifikata). Zatim na stranici za prijavu dodirnite „Pokušaj ponovo".

**Zaboravili ste lozinku ili vam je nalog zaključan?**
Tražite da šef smene (za ličnu lozinku člana) ili administrator resetuje lozinku ili otključa nalog.
