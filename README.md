# Stok Takip

Tkinter arayuzlu, SQLite veritabanli basit masaustu stok takip uygulamasi.

## Calistirma

```bash
python3 -m pip install -r requirements.txt
python3 main.py
```

Uygulama ilk acilista `stock_tracker.sqlite3` dosyasini olusturur.

## Excel ile urun yukleme

Excel dosyasinin ilk satiri su basliklarla ayni sirada olmalidir:

```text
kod | Ad | birim | stok | kritik stok | ürün açıklaması
```

`kod`, `Ad` ve `birim` zorunludur. `stok`, `kritik stok` ve `ürün açıklaması`
bos birakilabilir. Stok alanlari bos ise `0` kabul edilir.

## Test

```bash
python3 -m unittest
```
