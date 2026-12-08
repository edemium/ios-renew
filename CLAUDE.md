# ios-renew

Открытый (публичный) инструмент Edemium: продление бесплатной подписи Apple (Personal Team, 7 дней) своего iOS-приложения с Mac — LaunchAgent раз в час, xcodebuild + devicectl. Репозиторий `edemium/ios-renew` (публичный по решению владельца 08.12.2026).

- Происхождение: обезличенная версия скрипта продления приложения Data (`edemium/edm-data`, ios/scripts/renew.py), черновик сделала сессия «Проект Data» 08.12.2026.
- Файлы: `setup.py` (мастер: сам находит проект, схему, bundle/расширения, команду, телефон; `--dry-run`), `renew.py` (проверка/сборка/установка, `--force`, `--status`), `enable.py` (LaunchAgent после успешной установки), `config.example.json`, README.md (рус) + README.en.md, `assets/banner.png` (исходник `assets/banner.html`, снимок headless Chrome 1280×640).
- Статус: ранняя версия, на настоящем iPhone обезличенная версия ещё не прогонялась — прогон попросили сделать сессию Data. После прогона убрать в README «проходит проверку».
- Нельзя коммитить: config.json, status.json, *.mobileprovision, ProfileBackups, логи (в них team ID, UDID, пути с именем). Реальные bundle ID наших приложений и пути /Users/<имя> — не вписывать.
- Статья с описанием: https://edemium.ru/vibe/prilozhenie-na-iphone-bez-app-store/
- Не на сервере: это утилита для Mac пользователя, деплоя нет.
