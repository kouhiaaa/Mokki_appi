# Mökki-appi: jaetun kesämökin hallintasovellus — suunnitelma

## Tarkoitus ja miksi

Sovellus jolla usea eri mökkiporukka (ryhmä, "tenant") voi hallita saman jaetun
mökin käyttöä: viikkovaraukset, toistuvat kausityöt, pidemmän syklin
huoltomuistiot, ja viikonloppujen ruokakulujen jakaminen. Yksi omistaja
(Lauri) rakentaa ja ylläpitää sovellusta pitkäaikaisesti, ja käyttäjäkunta on
pieni (muutama mökkiporukka, kussakin ~5–15 henkeä). Tavoitteena ei ole
kaupallinen tuote vielä, vaan oikeasti toimiva työkalu omalle ja mahdollisesti
muiden mökkiporukoille, pidettynä yhdessä paikassa.

## Tavoitteet

- Useampi mökkiporukka voi käyttää samaa sovellusta toisistaan erillään: yksi
  ryhmä ei näe toisen ryhmän dataa missään tilanteessa.
- Admin perustaa ryhmän (nimeää mökin) ja kutsuu muut jäsenet kutsulinkillä/
  -koodilla. Ei itserekisteröitymistä ilman kutsua.
- Yksi käyttäjätili kuuluu tasan yhteen ryhmään. Jos sama henkilö on
  jäsenenä kahdessa eri mökkiporukassa, hän tarvitsee kaksi erillistä
  tiliä. Tämä valinta tehtiin tarkoituksella: se tekee ryhmärajauksesta
  rakenteellisesti pakotetun eikä vain sovelluslogiikan varaan jätetyn,
  mikä palvelee suoraan sitä ehdotonta anti-tavoitetta ettei yksi ryhmä
  pääse näkemään toisen dataa.
- Jäsenet varaavat viikkoja jaetusta kalenterista. Viikko = kalenteriviikko
  maanantaista sunnuntaihin. Varaus on poissulkeva: yksi viikko = yksi
  varaaja kerrallaan.
- Kausittaiset toistuvat työt (haravointi, vesien tyhjennys talveksi,
  rännien puhdistus) näkyvät avoimena tehtävälistana jonka kuka tahansa
  ryhmän jäsen voi "ottaa itselleen". Sovellus näyttää historian (kuka teki
  mitä ja milloin) jotta jäsenet voivat itse arvioida reiluutta — sovellus ei
  automaattisesti jaa tai pakota tehtäviä.
- Pidemmän syklin huoltotehtävät (esim. "terassin öljyäys joka 2. vuosi")
  tallennetaan väliajalla ja viimeisimmällä suorituspäivällä. Sovellus
  laskee ja näyttää milloin tehtävä on seuraavaksi ajankohtainen/myöhässä.
  Ei kulujen seurantaa tässä versiossa.
- Viikonlopun ruokakulut jaetaan kuittipohjaisella laskurilla: jäsen
  kirjaa maksun (summa + kuka maksoi + ketä koskee), sovellus laskee
  saldot ("kuka on kenelle velkaa"). Saldo on jatkuva koko ryhmälle
  (kuten oikea Splitwise), ei sidottu yksittäiseen varaukseen/reissuun
  eikä nollaudu automaattisesti. Sovellus ei siirrä rahaa itse; kun
  joku on maksanut velkansa pois ryhmän ulkopuolella, kuka tahansa
  jäsen voi merkitä sen "tasatuksi", jolloin se nollaa kyseisen saldon
  kirjaamalla siitä merkinnän historiaan.
- Toimii hyvin puhelimen selaimessa ja on asennettavissa puhelimen
  kotinäytölle PWA:na (oma ikoni, avautuu ilman selaimen osoiteriviä).
- Tietoturva on sisäänrakennettu alusta asti, ei jälkikäteen lisätty.

## Ei-tavoitteet (tietoisesti rajattu pois v1:stä)

- Natiivi mobiilisovellus (React Native/Flutter) tai sovelluskauppajakelu.
  PWA riittää tavoitteeseen "oma ikoni puhelimen kotinäytöllä" ilman
  kehittäjätilien kuluja tai ylläpitoa.
- Automaattinen/algoritminen kausitöiden jako tai pisteytys. Jäsenet
  näkevät historian ja päättävät itse.
- Huoltotehtävien kulujen linkittäminen ostoskori-laskuriin. Huoltomuistiot
  ovat puhtaasti päivämääräpohjaisia muistutuksia tässä versiossa.
- Maksujen oikea siirto/maksuintegraatio. Vain saldolaskenta, kuten
  Splitwise.
- Push-ilmoitukset (ei vahvistettu tarve; PWA:lla nämä ovat epäluotettavampia
  kuin natiivissa — jos tämä osoittautuu myöhemmin välttämättömäksi,
  natiivisovellus pitää harkita uudelleen).
- Useampi mökki per ryhmä. Oletus: yksi ryhmä = yksi mökki. (Merkitty
  oletukseksi alla — vahvista jos väärin.)

## Anti-tavoitteet (mikä tekisi tästä epäonnistumisen, vaikka se "toimisi")

- Tietoturva-aukko jossa yksi mökkiporukka pääsee näkemään toisen ryhmän
  varaukset, tehtävät tai kulut. Tämä on ehdoton anti-tavoite annetun
  tietoturvavaatimuksen vuoksi.
- Ostoskorin saldolaskenta on väärin tai epäselvä käyttäjille — kyse on
  oikeasta rahasta ihmisten välillä, luottamus tähän osaan on kriittinen.
- Kutsu-/liittymisprosessi on niin monimutkainen etteivät vähemmän
  tekniset perheenjäsenet (esim. isovanhemmat) pysty liittymään tai
  käyttämään kalenteria.

## Rajoitteet

- Yksi kehittäjä (agenttiavusteisesti) rakentaa ja ylläpitää pitkäaikaisesti
  → pysyttävä teknologiassa jota omistaja itse osaa lukea/debugata.
- Pieni käyttäjämäärä per ryhmä (~5–15), muutama ryhmä yhteensä → ei
  tarvetta suurelle skaalautuvuudelle, SQLite riittää.
- Matala kustannus: pyöriy ilmais-/halpatason hostingissa.
- Tietoturvavaatimukset (ks. "Päätetyt tekniset ratkaisut").

## Vaihtoehdot joita harkittiin

**Taustajärjestelmä + monivuokralaisuus (tenancy):**
- A) Python (FastAPI) + itse rakennettu kirjautuminen/tenancy SQLiteen.
- B) Next.js/React-frontend + Supabase (valmis auth + Postgres row-level
  security per ryhmä).
- **Valittu: A.** Peruste: tämä on henkilökohtainen projekti jota omistaja
  ylläpitää itse pitkään; Python-osaaminen on jo vahva, uuden stackin
  (React/Next.js/Supabase) opettelu olisi ylläpitoriski vaikka B nopeuttaisi
  alkuvaiheen auth-rakentamista.

**Mobiilijakelu:**
- 1) PWA (asennettava web-app, manifest + service worker).
- 2) Natiivi (React Native/Flutter) + sovelluskauppajakelu.
- 3) Pelkkä mobiiliystävällinen web-sivu ilman asennusta.
- **Valittu: 1 (PWA).** Peruste: saavuttaa tavoitteen "ikoni puhelimen
  kotinäytöllä kaikille" ilman kehittäjätilikuluja (Apple 99$/v, mahdollinen
  Mac-vaatimus), sovelluskauppaprosessia, tai uutta kieltä/kehystä.

## Päätetyt tekniset ratkaisut

- **Backend:** FastAPI (Python). Sisäänrakennettu pyyntöjen validointi
  Pydantic-malleilla tukee tietoturvaa suoraan.
- **Tietokanta:** SQLite (riittää tälle käyttäjämäärälle; voidaan vaihtaa
  Postgresiin myöhemmin jos tarve kasvaa, mutta ei v1:ssä).
- **Käyttöliittymä:** Palvelinpuolen renderöinti Jinja2-templateilla + HTMX
  kevyeen interaktiivisuuteen (ei raskasta JS-kehystä), pidetään
  mobiiliystävällisenä ja PWA-yhteensopivana.
- **PWA-kerros:** manifest.json + service worker asennettavuutta varten.
- **Hosting:** Fly.io tai Render (ilmais-/halpataso, HTTPS oletuksena).
  Täsmällinen valinta jätetty toteuttajalle (ks. alla).
- **Repo:** täysin uusi, erillinen git-repo, uusi kansio, julkaistaan
  GitHubiin erikseen tästä opinnäytetyö-reposta.

### Tietoturvavaatimukset (sitovia, ei valinnaisia)

- Salasanat hashataan bcryptillä tai argon2:lla, ei koskaan selkotekstinä
  tai omalla heikolla hashauksella.
- Istuntoevästeet: `HttpOnly`, `Secure`, `SameSite=Lax` tai tiukempi.
- Kutsutokenit: kryptografisesti satunnaisia, kertakäyttöisiä, vanhenevat
  (oletus 7 vrk, toteuttaja voi säätää).
- Jokainen tietokantakysely rajataan pyytäjän `group_id`:hen palvelinpuolella
  — ei koskaan luotettu pelkkään asiakaspuolen lähettämään ryhmätunnukseen.
  Tämä on monivuokralaisuuden tietoturvan ydin ja testattava eksplisiittisesti.
- SQL-injektiosuojaus: parametrisoidut kyselyt/ORM, ei koskaan merkkijonojen
  yhdistelyä SQL:ään.
- HTTPS pakollinen tuotannossa (hostingpalvelu hoitaa tämän oletuksena).
- Kirjautumis- ja kutsulinkin lunastusreiteillä nopeusrajoitus (rate
  limiting) raa'an voiman estämiseksi.
- Ei sähköpostijärjestelmää (SMTP) v1:ssä. Kutsulinkit jaetaan ryhmän
  toimesta sovelluksen ulkopuolella (esim. WhatsApp). Jos joku unohtaa
  salasanansa, admin generoi hänelle uuden kertakäyttöisen "aseta
  salasana" -linkin samalla periaatteella kuin kutsulinkit, ilman että
  sovellus lähettää mitään itse. Tämä on oma valintani: pitää hostingin
  yksinkertaisena ja halpana sopien pienelle, luotetulle käyttäjäkunnalle.

## Mitä jätetään toteuttajalle päätettäväksi

- Tarkka tietokantaskeema (taulut, sarakkeet, indeksit).
- Tarkka näkymien/sivujen ulkoasu ja navigaatio.
- Fly.io vs. Render -valinta (kumpikin täyttää vaatimukset).
- Testausstrategian yksityiskohdat (oletus: pytest, painotus
  tenancy-rajauksen ja saldolaskennan testaukseen anti-tavoitteiden vuoksi).
- CI/CD ei ole v1:n vaatimus (henkilökohtainen projekti), mutta toteuttaja
  voi ehdottaa kevyttä GitHub Actions -tarkistusta jos se ei lisää
  merkittävää työtä.
- Kutsutokenin tarkka voimassaoloaika (oletus 7 vrk, voi säätää).
