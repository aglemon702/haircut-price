# 매주 갱신 예약 (예시)

켜 두지 않았습니다. 켤 때는 아래 두 파일을 `~/.config/systemd/user/` 에 두고 경로를 자기 것으로 바꿉니다.

한국 지수는 일요일 0시(한국 시간)에 새 주를 시작합니다. 끝나는 시각은 주마다 다를 수 있어 하루에 두 번 확인하고, 새 주가 끝나지 않았으면 요청 한 번만 하고 끝냅니다.

`haircut-price.service`

```ini
[Unit]
Description=커트 얼마예요? 새 측정 주 확인
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=%h/haircut-price
# GENRANK_API_KEY=... 한 줄만 적고 chmod 600 으로 둔 파일. 저장소 밖에 둔다.
EnvironmentFile=%h/.config/haircut-price/env
Environment=SITE_URL=https://aglemon702.github.io/haircut-price
ExecStart=%h/haircut-price/.venv/bin/python -m haircut update --publish
```

`haircut-price.timer`

```ini
[Unit]
Description=커트 얼마예요? 새 측정 주 확인

[Timer]
OnCalendar=*-*-* 09,21:00:00 Asia/Seoul
Persistent=true

[Install]
WantedBy=timers.target
```

켜기 전에 손으로 한 번 돌려 봅니다.

```sh
python -m haircut update
systemctl --user enable --now haircut-price.timer
journalctl --user -u haircut-price.service
```

- 작업 폴더는 `git push origin` 이 되는 복제본이어야 하고, `user.name` 과 `user.email` 을 정해 둡니다.
- 동네별 공유 그림을 그리려면 `.venv` 에 `requirements.txt` 를 설치합니다.
- 실패하면 올라가 있는 사이트는 그대로 두고, 까닭을 기록에 남깁니다. 보름 넘게 새 자료가 없으면 화면에도 며칠 전 자료인지 보입니다.
