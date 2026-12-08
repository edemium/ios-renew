<p align="center">
  <img src="assets/banner-ru.png" alt="ios-renew — своё iOS-приложение без App Store и без $99 в год" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-101319?style=for-the-badge"></a>
  <img alt="macOS · Xcode 26+" src="https://img.shields.io/badge/macOS-Xcode%2026%2B-2f6fd0?style=for-the-badge&logo=apple&logoColor=white">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3%20%C2%B7%20no%20deps-6b3fd4?style=for-the-badge&logo=python&logoColor=white">
  <a href="https://edemium.ru/vibe/"><img alt="Edemium" src="https://img.shields.io/badge/by-Edemium-b4318f?style=for-the-badge"></a>
</p>

<p align="center">
  <b>Русский</b> · <a href="README.en.md">English</a>
</p>

---

С бесплатным Apple ID Xcode подписывает ваше приложение **на 7 дней**. Потом иконка остаётся, а приложение не открывается.

**ios-renew** живёт на вашем Mac и раз в час проверяет срок. За три дня до конца он сам пересобирает приложение и ставит его на iPhone поверх старого — по кабелю или по домашнему Wi-Fi. Данные приложения остаются на месте. Пароль от Apple ID он не спрашивает и не хранит.

> Так с ноября 2026 года живёт наше собственное приложение-календарь — без ручных продлений.
> Подробный разбор: [«Своё приложение на iPhone без App Store и $99»](https://edemium.ru/vibe/prilozhenie-na-iphone-bez-app-store/).

## Быстрый старт

Один раз подготовьте Mac и телефон ([что именно](#-один-раз-руками)), потом:

```bash
git clone https://github.com/edemium/ios-renew.git && cd ios-renew
python3 setup.py ~/Projects/MyApp
```

Мастер сам найдёт проект, схему, идентификаторы приложения и виджетов, вашу Personal Team и телефон, сохранит настройки, предложит сразу поставить приложение и включить проверку раз в час.

```text
ios-renew setup — keep your own iOS app alive with a free Apple ID

1. Xcode project
  ✓ MyApp.xcodeproj
  ✓ Scheme: MyApp
2. Bundle IDs and Personal Team
  ✓ App: com.example.myapp
  ✓ Extension: com.example.myapp.widgets
  ✓ Team: ABCDE12345
3. iPhone
  ✓ Device: iPhone · iPhone 17 Pro · Wi-Fi
4. Config
  ✓ Saved ~/Library/Application Support/ios-renew/myapp/config.json
```

Всё. Дальше Mac продлевает сам.

## Как это работает

```mermaid
flowchart TD
    A["⏰ Раз в час<br/>агент macOS"] --> B{"До конца подписи<br/>больше 3 дней?"}
    B -- да --> Z["💤 Ничего не делать"]
    B -- нет --> C{"iPhone виден?<br/>кабель или Wi-Fi"}
    C -- нет --> W["⏳ waiting_device<br/>повтор через час"]
    C -- да --> D["🔨 xcodebuild<br/>новая подпись на 7 дней"]
    D --> E{"Срок профиля<br/>стал позже?"}
    E -- нет --> N["⚠️ not_renewed<br/>+ уведомление"]
    E -- да --> F["📲 devicectl<br/>установка поверх"]
    F --> G["✅ installed"]
```

Что делает каждая проверка:

| Шаг | Зачем |
|---|---|
| Продление за 3 дня, а не в последний | Mac бывает выключен, телефон — в поездке. Запаса хватает, чтобы поймать момент, когда оба дома |
| Старые профили — в сторону перед сборкой | Иначе Xcode охотно переподпишет приложение тем же почти истёкшим профилем из кэша |
| Успех — только если срок сдвинулся | Сборка «прошла», а продления нет — самая коварная ошибка самодельных скриптов |
| Проверка приложения и каждого виджета | У каждого расширения свой профиль; один забытый — и виджет перестанет работать |
| Установка поверх, никогда не удаление | Удаление стирает данные приложения |
| Уведомление на Mac при сбое | Чтобы узнать за три дня до конца подписи, а не когда приложение не открылось |

## 🖐 Один раз руками

1. **Xcode → Settings → Accounts** — войти своим Apple ID.
2. Подключить iPhone кабелем, на телефоне нажать **«Доверять этому компьютеру»**.
3. Открыть проект: **Signing & Capabilities → Team** — ваша Personal Team, **Automatically manage signing** — включено. Нажать **Run**.
4. iPhone попросит включить **Режим разработчика**: Настройки → Конфиденциальность и безопасность.
5. Для продления по Wi-Fi: в **Finder** выбрать iPhone и включить **«Показывать этот iPhone, если он подключён к Wi-Fi»**.

## Команды

```bash
python3 setup.py [папка проекта]   # мастер настройки
python3 renew.py --force           # собрать и поставить прямо сейчас
python3 renew.py --status          # что сейчас со сроком и последней попыткой
python3 enable.py                  # включить проверку раз в час (после первой успешной установки)
touch "$RENEW_HOME/force-next-renewal"   # поставить при первой проверке, когда телефон будет рядом
```

`RENEW_HOME` — папка с настройками и журналами одного приложения на одном телефоне. Мастер показывает готовые команды с нужным путём. По умолчанию: `~/Library/Application Support/ios-renew/<имя>`.

Новая версия приложения ставится тем же способом: собрали изменения — `renew.py --force`.

## Статусы

| | Статус | Что значит | Что делать |
|---|---|---|---|
| ✅ | `installed` | продлено и поставлено | ничего |
| ⏳ | `waiting_device` | телефон не виден | подождать: проверка через час. Обычно он не в домашнем Wi-Fi |
| ⚠️ | `not_renewed` | Xcode взял старый профиль | `renew.py --force`; если повторяется — один раз собрать из Xcode |
| ❌ | `failed` | сборка или установка не прошла | `last-build.log` и `last-command-error.log` в папке `RENEW_HOME` |

## Ограничения бесплатного аккаунта

По [странице Apple](https://developer.apple.com/support/compare-memberships/):

| | Бесплатный Apple ID |
|---|---|
| Срок подписи | 7 дней |
| Своих приложений на устройство | до 3 |
| Новых App ID | до 10 за 7 дней |
| Устройств | до 3 |
| Пуши с сервера, iCloud | нет |
| Виджеты, местные уведомления, Live Activity с телефона | да |

> [!IMPORTANT]
> Это инструмент **для своих приложений на своих устройствах**. Раздать приложение клиентам или сотрудникам так нельзя — для этого платная программа Apple Developer и TestFlight или App Store.

## Частые вопросы

<details>
<summary><b>Xcode пишет «No Accounts», продление встало</b></summary>

Известная особенность: после сборок из командной строки Xcode иногда сам выходит из Apple ID. Вы получите уведомление. Лечится только руками: проект → Signing & Capabilities → Team → **Add an Account…** — и войти снова. Потом `renew.py --force`.
</details>

<details>
<summary><b>Телефон рядом, а статус waiting_device</b></summary>

Почти всегда телефон в другой сети или долго спит. Подключите кабель или дождитесь следующей проверки. Проверить, видит ли Mac телефон: `xcrun devicectl list devices`.
</details>

<details>
<summary><b>Mac был выключен неделю — что с приложением?</b></summary>

Приложение не будет открываться, пока Mac его не переподпишет. Данные при этом не пропадут. Как только Mac и телефон окажутся в одной сети, продление пройдёт само (или сразу: `renew.py --force`).
</details>

<details>
<summary><b>Не ставится: нет места</b></summary>

На устройстве уже три приложения с бесплатной подписью. Удалите одно из них — но не то, данные которого вам нужны.
</details>

<details>
<summary><b>Можно несколько приложений или второй телефон?</b></summary>

Да: одна папка `RENEW_HOME` = одно приложение на одном телефоне. Запустите `setup.py` ещё раз — он создаст новую папку и отдельную проверку. Помните про лимит: до трёх устройств и трёх приложений на устройство.
</details>

<details>
<summary><b>Это безопасно? Мой пароль куда-то уходит?</b></summary>

Нет. Скрипты не спрашивают и не хранят пароль — сборку подписывает Xcode тем входом, который у него уже есть. Ничего, кроме того, что делает сам Xcode, в интернет не отправляется. Код — три небольших файла на Python без зависимостей, его можно прочитать за десять минут.
</details>

<details>
<summary><b>А AltStore, SideStore, Sideloadly?</b></summary>

Они удобны, когда у вас только готовый `.ipa`. ios-renew — для тех, у кого есть исходный код в Xcode: пароль не уходит в стороннюю программу, а новая версия ставится той же командой, что и продление.
</details>

## Что не выкладывать

`config.json`, `status.json`, папку `ProfileBackups`, файлы `.mobileprovision` и журналы сборки: в них ID команды, идентификатор телефона и пути с вашим именем пользователя. Всё это уже в `.gitignore`.

## Статус проекта

Ранняя версия. Логика взята из рабочего скрипта, которым мы продлеваем своё приложение; эта обезличенная версия проходит проверку на настоящем iPhone. Mac Catalyst пока не поддерживается. Нашли ошибку — [откройте issue](https://github.com/edemium/ios-renew/issues).

---

<p align="center">
  Сделано в <a href="https://edemium.ru/vibe/">Edemium</a> — доводим вайбкод-проекты до прода: сервер, пуши, TestFlight, App Store.<br>
  <sub>MIT · используйте как хотите</sub>
</p>
