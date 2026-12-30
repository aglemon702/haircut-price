# 매주 갱신

서버의 사용자 systemd 타이머로 켜 두었습니다. 한국 지수는 일요일 0시(한국 시간)에 새 주를 시작하고 끝나는 시각은 주마다 다를 수 있어, 하루에 두 번 새 주가 끝났는지 확인합니다. 새 주가 없으면 요청 한 번만 하고 끝내고, 있으면 받아서 만들고 시험한 뒤 `gh-pages` 에 올립니다.

아래 두 파일을 `~/.config/systemd/user/` 에 둡니다.

`haircut-price.service`

```ini
[Unit]
Description=커트 얼마예요? 새 측정 주 확인

[Service]
Type=oneshot
WorkingDirectory=%h/.local/share/haircut-price
# API 키 한 줄만 든 파일. 저장소 밖에 chmod 600 으로 둔다.
LoadCredential=genrank:%h/.local/state/haircut-price/genrank.key
Environment=SITE_URL=https://aglemon702.github.io/haircut-price
ExecStart=/bin/sh -c 'GENRANK_API_KEY="$$(cat "$$CREDENTIALS_DIRECTORY/genrank")" exec .venv/bin/python -m haircut update --publish'
TimeoutStartSec=30min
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

```sh
systemctl --user daemon-reload
systemctl --user enable --now haircut-price.timer    # 켜기
systemctl --user disable --now haircut-price.timer   # 끄기
systemctl --user list-timers haircut-price.timer     # 다음 실행 시각
journalctl --user -u haircut-price.service           # 기록
```

- 작업 폴더는 `git push origin` 이 되는 복제본이어야 하고, `user.name` 과 `user.email` 을 정해 둡니다. 코드를 고쳐 `main` 에 올렸으면 이 복제본에서도 `git pull` 을 합니다.
- 사이트가 1MB를 넘어 푸시가 HTTP 401로 끊길 수 있습니다. 복제본에 `git config http.postBuffer 104857600` 을 해 둡니다.
- 동네별 공유 그림을 그리려면 `.venv` 에 `requirements.txt` 를 설치합니다.
- 로그인하지 않아도 돌게 하려면 `loginctl enable-linger` 를 한 번 해 둡니다.
- 실패하면 올라가 있는 사이트는 그대로 두고, 까닭을 기록에 남깁니다. 보름 넘게 새 자료가 없으면 화면에도 며칠 전 자료인지 보입니다.
