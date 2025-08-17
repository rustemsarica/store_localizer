# 📝 Mesaj Dosyaları Kullanım Kılavuzu

Bu dizin, uygulamanın çok dilli mesaj sistemini yönetir. Her dil için ayrı JSON dosyası kullanılır.

## 📁 Dosya Yapısı

```
messages/
├── README.md          # Bu dosya
├── tr.json           # Türkçe mesajlar
├── en.json           # İngilizce mesajlar
└── [dil_kodu].json   # Diğer diller için
```

## 🔧 Yeni Dil Ekleme

1. Yeni bir JSON dosyası oluşturun: `[dil_kodu].json`
2. Mevcut dosyalardan birini kopyalayın
3. Mesajları çevirin
4. Uygulamayı yeniden başlatın veya "Reload messages" seçeneğini kullanın

### Örnek: Fransızca Ekleme

```bash
# tr.json dosyasını kopyala
cp tr.json fr.json

# fr.json dosyasını düzenle
# Tüm mesajları Fransızcaya çevir
```

## 📝 Mesaj Formatı

### Basit Mesaj
```json
{
  "welcome": "🏪 App Store & Play Store Translation Manager"
}
```

### Parametreli Mesaj
```json
{
  "project_created": "✓ Project '{name}' created!",
  "character_count": "{field}: {count}/{limit} characters ({percentage:.1f}%) {status}"
}
```

### Parametreler
- `{name}`: Proje adı
- `{current}`: Mevcut değer
- `{id}`: ID değeri
- `{count}`: Sayı
- `{model}`: Model adı
- `{date}`: Tarih
- `{lang}`: Dil kodu
- `{language}`: Dil adı
- `{locale}`: Locale kodu
- `{field}`: Alan adı
- `{limit}`: Limit değeri
- `{percentage}`: Yüzde
- `{status}`: Durum
- `{text}`: Metin

## 🔄 Mesaj Güncelleme

### Uygulama Çalışırken
1. Ana menüden "4. Reload messages" seçin
2. Mesajlar otomatik olarak yeniden yüklenir

### Uygulama Kapalıyken
1. JSON dosyalarını düzenleyin
2. Uygulamayı yeniden başlatın

## ⚠️ Önemli Notlar

### Dosya Adlandırma
- Dosya adları küçük harfle olmalı
- Dil kodu + `.json` formatında olmalı
- Örnek: `tr.json`, `en.json`, `fr.json`

### JSON Formatı
- UTF-8 encoding kullanın
- Geçerli JSON formatında olmalı
- Tırnak işaretlerine dikkat edin

### Eksik Mesajlar
- Eksik mesajlar için İngilizce fallback kullanılır
- Hiç mesaj bulunamazsa anahtar döndürülür

## 🛠️ Hata Ayıklama

### Mesaj Yüklenmiyor
```bash
# Dosya izinlerini kontrol edin
ls -la messages/

# JSON formatını kontrol edin
python -m json.tool messages/tr.json
```

### Karakter Sorunları
- UTF-8 encoding kullandığınızdan emin olun
- Özel karakterleri doğru yazdığınızdan emin olun

## 📋 Desteklenen Diller

- `tr` - Türkçe
- `en` - İngilizce
- `fr` - Fransızca (eklenebilir)
- `de` - Almanca (eklenebilir)
- `es` - İspanyolca (eklenebilir)
- `it` - İtalyanca (eklenebilir)
- `pt` - Portekizce (eklenebilir)
- `ru` - Rusça (eklenebilir)
- `ja` - Japonca (eklenebilir)
- `ko` - Korece (eklenebilir)
- `zh` - Çince (eklenebilir)

## 🎯 En İyi Uygulamalar

1. **Tutarlılık**: Tüm dillerde aynı mesaj anahtarlarını kullanın
2. **Parametreler**: Parametreleri doğru sırada kullanın
3. **Test**: Yeni mesajları test edin
4. **Yedekleme**: Mesaj dosyalarını yedekleyin
5. **Versiyonlama**: Mesaj değişikliklerini versiyonlayın

## 🔧 Gelişmiş Özellikler

### Dinamik Mesaj Yükleme
```python
# Mesajları yeniden yükle
app.reload_messages()

# Belirli bir dil için mesaj al
message = app.t("welcome")
```

### Mesaj Kontrolü
```python
# Mesaj var mı kontrol et
if "welcome" in app.messages[app.current_language]:
    print("Mesaj mevcut")
```

Bu sistem sayesinde uygulamanızı kolayca çok dilli hale getirebilir ve mesajları dinamik olarak yönetebilirsiniz! 