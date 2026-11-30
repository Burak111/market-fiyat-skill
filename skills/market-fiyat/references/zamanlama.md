# Haftalık otomatik çalıştırma

Tam tarama 2,5–3,5 saat sürer. Bilgisayarın açık olduğu ve az kullanıldığı bir zaman seçin (ör. cumartesi sabahı). Görevi kurmadan önce kullanıcıya ne kurulacağını söyleyip onay alın.

Aşağıda `<PYTHON>` Python'un tam yolu (`where python` / `which python3`), `<SKILL>` bu skill'in klasörüdür.

## Windows (Görev Zamanlayıcı)

PowerShell'de, pencere açmadan (`pythonw.exe`) her cumartesi 08:00'de; bilgisayar o saatte kapalıysa açıldığında çalışır:

```powershell
$py = (Get-Command python).Source -replace 'python\.exe$', 'pythonw.exe'
$act = New-ScheduledTaskAction -Execute $py -Argument '"<SKILL>\scripts\topla.py"' -WorkingDirectory '<SKILL>\scripts'
$trg = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At 8am
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 6)
Register-ScheduledTask -TaskName 'Market Fiyatlari Haftalik' -Action $act -Trigger $trg -Settings $set
```

Veri klasörü varsayılan dışındaysa görevden önce kullanıcı ortam değişkeni olarak ayarlayın:
`[Environment]::SetEnvironmentVariable('MARKET_FIYAT_KLASOR', 'D:\MarketFiyat', 'User')`

Kaldırmak için: `Unregister-ScheduledTask -TaskName 'Market Fiyatlari Haftalik'`

Uyku: tarama sürerken bilgisayarın uykuya geçmemesi gerekir (Ayarlar → Sistem → Güç → uyku süresini uzatın ya da görev saatinde fişe takılı bırakın).

## macOS / Linux (cron)

`crontab -e` ile şu satırı ekleyin (her cumartesi 08:00):

```
0 8 * * 6 cd "<SKILL>/scripts" && <PYTHON> topla.py >/dev/null 2>&1
```

macOS'ta Mac uykudayken cron çalışmaz; `pmset` ile uyandırma ayarlayın ya da o saatte açık bırakın.
