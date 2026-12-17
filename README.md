# Bitcoin duomenų analizė

3-ioji papildoma blokų grandinių technologijų užduotis. Pasirinktos visos trys dalys.

| Dalis | Katalogas | Kas tikrinama |
|---|---|---|
| 1. Merkle medis | `merkle/` | Istorinio ir regtest blokų šaknys, ribiniai atvejai |
| 2. Nuosavas mazgas | `node/` | Regtest mokėjimas prieš ir po bloko |
| 3. Python analizė | `python/` | RPC, mokestis, SegWit, išėjimų suma ir bloko antraštė |

## Aplinka

- C++11 ar naujesnis kompiliatorius, GNU Make, `pkg-config` ir `libbitcoin-system` **v3.8.0** (`b60f86ff4ea5ee2c83b2b2cabb4aeed86bb4e69d1`). C++ daliai tinka Linux, WSL arba aplinka su tai pačiai įrankių grandinei sukompiliuota biblioteka.
- Windows 64 bitų Bitcoin Core **28.0** arba naujesnis su `getrawtransaction` verbosity 2 ir PowerShell 7. Mazgas ir Python klientas veikia vietiniame `regtest`, RPC prievadas `18443`.
- Python 3.12 ir `python-bitcoinlib==0.12.2`. Priklausomybė nurodyta `python/requirements.txt`.

### Libbitcoin diegimas

Ubuntu 22.04 sistemoje reikia `build-essential`, `autoconf`, `automake`, `libtool`, `pkg-config`, `git` ir `libboost-all-dev` (Boost 1.74). Įdiegimui naudojama `libbitcoin/secp256k1` šakos `version7` versija su recovery moduliu. Toliau nurodytas vietinis `$HOME/libbitcoin` prefiksas.

```bash
git clone --branch version7 https://github.com/libbitcoin/secp256k1.git
cd secp256k1
git checkout 16710e06eaa9f6a0e2cbd7a2585212affc8935f4
./autogen.sh
./configure --prefix="$HOME/libbitcoin" --enable-module-recovery --disable-shared
make
make install
cd ..
git clone --branch v3.8.0 https://github.com/libbitcoin/libbitcoin-system.git
cd libbitcoin-system
export PKG_CONFIG_PATH="$HOME/libbitcoin/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
./autogen.sh
./configure --prefix="$HOME/libbitcoin" --disable-shared --without-tests --without-examples
make
make install
```

Grįžus į šios užduoties katalogą, su tuo pačiu `PKG_CONFIG_PATH` paleisti `pkg-config --modversion libbitcoin-system`, `g++ --version` ir `make`. Faktinę aplinką aprašyti pagal savo paleidimą. Naudojant MSYS2 ir Windows skirtą biblioteką, `make EXEEXT=.exe` sukuria `run_merkle.exe`.

### VS Code rodo klaidą ties `<bitcoin/system.hpp>`

> `#include errors detected. Please update your includePath.`

Jei Ubuntu terminale `make test` praeina, šis pranešimas yra VS Code IntelliSense diagnostika. Biblioteka įdiegta Ubuntu aplinkoje, kataloge `$HOME/libbitcoin/include`. Windows C/C++ konfigūracija šio kelio automatiškai neranda.

1. VS Code paspausti **Ctrl+Shift+P** ir pasirinkti **WSL: Reopen Folder in WSL**. Jei komandos nėra, įdiegti Microsoft **WSL** plėtinį.
2. Patikrinti, ar apatiniame kairiajame kampe rodoma **WSL: Ubuntu-22.04**. Jei VS Code pasiūlo, įdiegti **C/C++** plėtinį WSL aplinkoje.
3. Jei įspėjimas lieka, vykdyti **C/C++: Select IntelliSense Configuration** ir pasirinkti **Linux**. Projekto konfigūracijoje jau nurodyti `/usr/bin/g++` ir `$HOME/libbitcoin/include`.

Paleisti `make test` VS Code WSL terminale. Jei naujame terminale biblioteka nerandama, pirma nustatyti `PKG_CONFIG_PATH` pagal diegimo skyrių.

`pkg-config --modversion libbitcoin-system` paleisti tame pačiame terminale, kuriame bus kompiliuojama. Jei paketas nerandamas, reikia įdiegti biblioteką arba įtraukti katalogą, kuriame yra `libbitcoin-system.pc`, į `PKG_CONFIG_PATH`.

- **Linux arba WSL.** Įdiegti biblioteką pagal ankstesnį skyrių. Jei naudojama WSL, atidaryti repozitoriją per „WSL: Reopen Folder in WSL“, pasirinkti `Linux` C/C++ konfigūraciją ir tame terminale vykdyti `make test`.
- **Windows su MSYS2 UCRT64.** Naudoti šiai įrankių grandinei sukompiliuotą biblioteką. VS Code antraščių ieško numatytajame kompiliatoriaus įtraukimo kelyje ir `%USERPROFILE%\libbitcoin\include`. Jei įdiegta kitur, nustatyti `LIBBITCOIN_ROOT` į diegimo katalogą ir iš naujo paleisti VS Code. Nustačius `PKG_CONFIG_PATH`, PowerShell terminale vykdyti `mingw32-make EXEEXT=.exe test`.

## 1 dalis. Merkle medis su Libbitcoin

```bash
make
./run_merkle
make test
./run_merkle TXID1 TXID2
```

- Lapai yra bloko `txid` eilės tvarka, įskaitant coinbase. `decode_hash` konvertuoja rodomą txid į vidinę 32 baitų tvarką. Kiekvienai porai taikoma `SHA256d(kairė || dešinė)` lygiai 64 baitams. Nelyginis paskutinis lapas dubliuojamas kiekviename lygyje. Vienas lapas jau yra šaknis.
- Bloko **100000** vektorius paimtas iš užduoties. Laukiama šaknis yra `f3e94742aca4b5ef85488dc37c06c3282295ffec960994b2c0d5ac2a25a95766`. Ją galima palyginti su [nepriklausomu bloko įrašu](https://bitref.com/api/) arba kurso mazge vykdyti `bitcoin-cli -main getblockheader $(bitcoin-cli -main getblockhash 100000)` ir palyginti `merkleroot`.
- `make test` patikrina 1, 2, 3 ir 5 lapus, istorinę šaknį, tuščią įvestį, blogą hex, pakeistą ar sukeistą lapą ir netinkamą baitų tvarką. Regtest dalyje pasirenkamas blokas su coinbase ir mokėjimu.
- 2-osios užduoties integracijai `merkle/main.cpp` ir `Makefile` sudaro atskirą demonstracinį modulį. Nukopijavus juos į `uzduotis-2/bitcoin-merkle/` (išlaikant `merkle/main.cpp` kelią), iš `uzduotis-2/` paleidžiama `make -C bitcoin-merkle test`. Senos mokomosios grandinės kompiliavimo komandos šiam moduliui nereikalingos. Integracijai skirta atskira žyma `a3-merkle` tame repozitorijoje.

### 1 dalies rezultatas. Istorinio bloko Merkle saknis

Ubuntu 22.04 (WSL) aplinkoje programa sukompiliuota su Libbitcoin System 3.8.0. `make test` pateike 11 `PASS` rezultatu. Paleidus `./run_merkle`, apskaiciuota Bitcoin bloko 100000 Merkle saknis sutapo su laukta:

```text
f3e94742aca4b5ef85488dc37c06c3282295ffec960994b2c0d5ac2a25a95766
```

Regtest bloke **102** programa perskaičiavo Merkle šaknį iš coinbase ir mokėjimo transakcijų ID. Rezultatas sutapo su Bitcoin Core RPC lauku `merkleroot`:

```text
59c77f357f0289679d88a4683ef316f51ba1ba320a25475fd7b8e47fe6191e47
```

## 2 dalis. Bitcoin Core regtest mazgas

Iš [oficialaus Bitcoin Core puslapio](https://bitcoincore.org/en/download/) atsisiųsti Windows ZIP, `SHA256SUMS` ir `SHA256SUMS.asc`. Vykdyti oficialias Windows tikrinimo instrukcijas. Išsaugoti `Get-FileHash -Algorithm SHA256` palyginimą su `SHA256SUMS` ir `gpg --verify SHA256SUMS.asc SHA256SUMS` išvestį su patikimais leidėjų raktų atspaudais.

PowerShell 7, repozitorijos šaknyje, pakeitus kelią į išarchyvuotą `bin` katalogą:

```powershell
$bin = 'C:\path\to\bitcoin\bin'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r python/requirements.txt
.\node\run_lab.ps1 -BitcoinBin $bin -Python .\.venv\Scripts\python.exe
```

Parametras `-NodeOnly` paleidžia tik mazgo laboratoriją. Pridėjus `-Merkle .\run_merkle.exe`, ta pati laboratorija perskaičiuoja regtest šaknį iš `getblock` grąžintų txid ir palygina su `merkleroot`. Jei C++ programa sukompiliuota Linux ar WSL, perduoti jai du `tx` sąrašo txid iš `getblock <blockhash>` rankiniu būdu.

1. Skriptas paleidžia mazgą naujame kataloge ir išsaugo versijas, stebėjimo laiką bei `getblockchaininfo`, `getnetworkinfo`, `getconnectioncount` atsakymus.
2. Sukuria `MIF` ir `student` pinigines. Iškasus 101 bloką šviežioje grandinėje pirmas 50 BTC coinbase atlygis tampa išleidžiamas. Prieš siunčiant išsaugomas `listunspent`.
3. Iš `MIF` siunčia 1 regtest BTC. Išsaugo įrašą mempool ir gavėjo 0 patvirtinimų būseną. Iškasus dar vieną bloką gavėjo piniginė rodo 1 patvirtinimą. Mempool priėmimas ir patvirtinimas bloke yra atskiri veiksmai.

`node/evidence/` kiekvienam paleidimui sukuriamas atskiras aplankas. Išsaugoti konkretaus savo paleidimo JSON, raw hex ir patikrų rezultatus pateikimui. Mokėjimo ir bloko ID imti iš `06_ids.txt`. Mazgas naudoja vietinį `.cookie`, o pateikimui pakanka laboratorijos išvesčių, pvz., JSON ir raw hex. Piniginių ir mazgo katalogas laikomas atskirai.

## 3 dalis. Python RPC analizė

`run_lab.ps1` vykdo visas tris programas, kol mazgas veikia, tada tvarkingai jį sustabdo. Jei mazgas paleistas atskirai, aktyviame terminale nurodyti jo duomenų katalogą ir iš `06_ids.txt` paimti konkrečius identifikatorius:

```powershell
$env:LAB_DIR = 'C:\path\to\bitcoin-regtest-a3'
$run = 'node/evidence/KONKRETAUS_PALEIDIMO_APLANKAS'
.\.venv\Scripts\python.exe python/rpc_example.py
.\.venv\Scripts\python.exe python/rpc_transaction.py $txid $block --recipient $recipient --prevouts "$run/03_prevouts.json"
.\.venv\Scripts\python.exe python/rpc_block.py $block
```

### `rpc_example.py`

Rodo grandinę, blokus, antraštes, `initialblockdownload`, programos versiją, ryšių skaičių ir UTC laiką. Tinklas nustatomas pagal `getblockchaininfo.chain`. Izoliuotam regtest mazgui normalu neturėti ryšių ar turėti seną paskutinį bloką.

### `rpc_transaction.py`

- `getrawtransaction` su bloko hash grąžina raw hex, kurį interpretuoja `decoderawtransaction`. Įėjimo pora `(txid, vout)` nurodo ankstesnį išėjimą. Vertė imama iš išsaugoto `listunspent` arba Bitcoin Core grąžinto `prevout`, o programa parodo šaltinį.
- Nauji išėjimai rodomi su suma, skripto tipu ir adresu, jei skriptas turi vieną adresą. Gavėjas nustatomas pagal laboratorijoje sukurtą adresą ir 1 BTC mokėjimo sumą, o ne pagal išėjimo numerį. Kitas išėjimas gali būti siuntėjo grąža.
- Mokestis yra ankstesnių išėjimų suma atėmus naujų išėjimų sumą. Skaičiuojama sveikais satošiais. Rezultatas lyginamas su siuntėjo `MIF` piniginės RPC `gettransaction.fee` absoliučia verte.
- Abiem pavyzdžiams rodomi `scriptSig`, witness, `txid`, `wtxid`, `size`, `weight` ir `vsize`. `txid` maišai skaičiuojama serializacija be witness, `wtxid` maišai naudojami visi baitai. `weight = 3 × base_size + size`, `vsize = ceil(weight / 4)`. Legacy pavyzdžio `txid` ir `wtxid` sutampa, o jo 258 B dydis atitinka 1032 WU ir 258 vB. 4 000 000 WU yra bloko svorio riba.

### `rpc_block.py`

Programa vienu `getblock <hash> 2` atsakymu gauna transakcijas ir susumuoja jų išėjimus. Suma apima coinbase ir grąžą. Iš dekoduotų laukų atkuria 80 baitų antraštę. Joje yra 4 baitų versija, apversti 32 baitų ankstesnio bloko hash ir Merkle šaknis bei po 4 baitus laukams `time`, `bits` ir `nonce`. Skaičiai įrašomi pradedant mažiausiai reikšmingu baitu (*little-endian*). Atkurta antraštė lyginama su raw RPC reikšme, o SHA256d su bloko hash. Pakeisto `nonce` hash patikra parodo, kad hash priklauso nuo antraštės baitų. Pilnai bloko validacijai reikia papildomų taisyklių ir grandinės būsenos.

## Patikros ir šaltiniai

| Patikra | Ko ieškoti |
|---|---|
| `make test` | Visi Merkle atvejai `PASS` |
| `.\.venv\Scripts\python.exe -m unittest discover -s python` | Genesis antraštė, išsaugotas ir trūkstamas prevout, išėjimas be adreso |
| `04_before_wallet.json`, `05_after_wallet.json` | Tas pats txid, patvirtinimų pokytis iš 0 į 1 |
| `09_transaction.txt` | Sutampantis mokestis, abiejų transakcijų ID ir dydžiai |
| `10_block.txt` | Sutampanti raw antraštė ir hash, kitas hash pakeitus nonce |

Gyvo paleidimo metu Windows aplinkoje su Bitcoin Core 32.1 mokėjimo patvirtinimų skaičius pasikeitė iš 0 į 1. Python 3.12.11 programos patikrino 282 sat mokestį pagal siuntėjo piniginę, legacy ir SegWit transakcijų serializaciją bei 80 baitų bloko antraštę. Apskaičiuota antraštė ir bloko hash sutapo su RPC atsakymais, o pakeitus `nonce` hash pasikeitė.

Pateikiant pridėti savo paleidimo rezultatus, nurodyti OS, kompiliatoriaus, Python ir Bitcoin Core versijas bei galutinę repozitorijos žymą. Istorinio bloko šaknis ir legacy pavyzdys yra pastovios reikšmės. Regtest identifikatoriai ir išėjimų eiliškumas priklauso nuo konkretaus paleidimo.

- [Libbitcoin System v3.8.0](https://github.com/libbitcoin/libbitcoin-system/tree/v3.8.0)
- [Bitcoin Core RPC dokumentacija](https://bitcoincore.org/en/doc/28.0.0/)
- [BIP 141](https://github.com/bitcoin/bips/blob/master/bip-0141.mediawiki)
- [Mastering Bitcoin, Alice legacy transakcija](https://apprize.best/payment/bitcoin_3/3.html)

## DI naudojimas

Dokumentacijai bei testų atlikimui buvo naudotas chatgpt "codex". Platesnis DI naudojimas buvo aprašant kodėl rodoma klaida prie bitcoin/system.hpp
