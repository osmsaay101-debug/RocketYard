# Rocket Yard — 2 oyunculu duman testi (smoke test)

Editörü açar, `Map_Island_Main` üzerinde **dinleyen sunucu + 1 istemci** ile PIE başlatır, ölçer, ekran görüntüsü alır ve editörü kendisi kapatır. Yaklaşık 2–4 dakika sürer; editör açıksa önce kapatın.

## Tek komutla çalıştırma
Repo kökünde, PowerShell'de:

```powershell
powershell -ExecutionPolicy Bypass -File Tools\Tests\run_smoke_test.ps1
```

- Motor yolu bulunamazsa ekleyin: `-EngineDir "D:\Epic Games\UE_5.8"`. Ya da `UE_ROOT` ortam değişkenine yazın.
- Pencereyi görmek için: `-ShowWindow`. Varsayılan olarak editör pencere açmadan çalışır (`-RenderOffscreen`).
- Çıkış kodu: `0` = PASS, `1` = FAIL, `2` = çalıştırılamadı (motor yok, zaman aşımı, sonuç yok).
- Önce editör modülü derlenmiş olmalı. Repodaki `UnrealEditor-RocketYard.dll` yeterli; kaynak değiştiyse `Build.bat RocketYardEditor Win64 Development` çalıştırın.

Başlatıcı olmadan, elle:

```powershell
& "<UE_5.8>\Engine\Binaries\Win64\UnrealEditor.exe" "<repo>\RocketYard.uproject" -ExecCmds="py <repo>/Tools/Tests/smoke_test_2p.py" -unattended -nosplash -nosound -RenderOffscreen "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNetMode=PIE_ListenServer,[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNumberOfClients=2,[/Script/UnrealEd.LevelEditorPlaySettings]:RunUnderOneProcess=True"
```

`-ini` kısmı PIE'yi "dinleyen sunucu, 2 oyuncu, tek süreç" yapar. Python bu ayarlara erişemiyor; ayar sadece bu çalıştırma için geçerlidir, kayıtlı ayarlarınızı değiştirmez.

## Ne ölçülür, ne kontrol edilir
Her mahkûm için, sunucu ve istemci dünyasında ayrı ayrı:

| Ölçüm | Kontrol |
| :--- | :--- |
| PIE dünya sayısı | 2 dünya var; her biri 2 mahkûm görüyor |
| Doğma konumu | (sadece loglanır) |
| Göğüs kartı numarası | Benzersiz, 1000–9999 arası; istemci aynı numaraları görüyor |
| Yürüme hızı (en yüksek anlık hız) | > 100 cm/sn |
| Koşma hızı (koşma tuşu basılı) | Yürümenin en az 1,2 katı |
| Stamina | Koşarken düşüyor (sunucu ve istemci) |
| Zıplama yüksekliği | > 20 cm |
| Sunucu/istemci konum farkı (kart numarasıyla eşleşir) | < 50 cm |

Sınır değerler `smoke_test_2p.py` dosyasının başında (`MIN_WALK_CM_S`, `SPRINT_FACTOR`, `MIN_JUMP_CM`, `MAX_POS_DIFF_CM`).

Koşma tuşu `ACH_Prisoner::Debug_SetSprintKey` ile basılır. Bu fonksiyon tuşla aynı kodu çalıştırır ve yalnızca editör build'inde vardır. Python'dan verilen klavye girdisi sadece odaktaki PIE penceresine ulaştığı için bu yol seçildi.

## Çıktılar
`Saved/SmokeTest/<tarih_saat>/` klasörüne yazılır (Saved/ repoya girmez):

- `smoke_log.txt`: okunabilir log; her kontrol `PASS` / `FAIL` satırı.
- `result.json`: bütün ölçümler ve kontroller; en sonda `"result": "PASS"` ya da `"FAIL"`.
- Ekran görüntüleri:
  - `cam_overview.png`, `cam_dorm_pier.png`, `cam_guard_ship.png`: sabit kameralar.
  - `spawn_server_view.png`, `spawn_client_view.png`, `end_*_view.png`: oyuncunun arkasından.

Editörün kendi logu `Saved/Logs/RocketYard.log`; test satırları `SMOKE` ile başlar.

## PR'a nasıl eklenir
PR açıklamasının **Test** bölümüne `smoke_log.txt` içindeki `RESULT` satırını ve FAIL varsa o satırları yapıştırın. Görsel bir değişiklik yaptıysanız ilgili ekran görüntüsünü ekleyin.

## Sorun giderme
- **"UnrealEditor.exe bulunamadı":** `-EngineDir` verin.
- **Zaman aşımı:** İlk açılışta shader derlemesi uzun sürebilir. Bir kez editörü normal açıp kapatın, sonra tekrar deneyin. Ya da `-TimeoutSeconds 1200` verin.
- **"Sonuç klasörü oluşmadı":** `Saved/Logs/RocketYard.log` içinde `LogPython: Error` satırlarına bakın.
- **"Debug_SetSprintKey missing":** Editör modülünü yeniden derleyin.
- **Sabit kameralar boş bir yeri gösteriyor:** Harita değişmiş olabilir. `FIXED_CAMERAS` listesindeki konumları güncelleyin.
