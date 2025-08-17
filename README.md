# 🏪 App Store & Play Store Çeviri Yöneticisi

Bu uygulama, App Store ve Google Play Store uygulamalarınızın çevirilerini otomatik olarak yönetmenizi sağlayan kapsamlı bir konsol uygulamasıdır.

## ✨ Özellikler

- **Çoklu Platform Desteği**: App Store Connect ve Google Play Console entegrasyonu
- **Otomatik Çeviri**: OpenAI GPT-3.5 ile profesyonel çeviri
- **Proje Yönetimi**: Her uygulama için ayrı proje oluşturma ve yönetme
- **JSON Dosya Desteği**: Çevirileri JSON formatında kaydetme ve yükleme
- **Kullanıcı Dostu Arayüz**: Kolay kullanılabilir konsol menüsü
- **40+ Dil Desteği**: App Store ve Play Store'un desteklediği tüm diller

## 🚀 Kurulum

### 1. Gereksinimler

- Python 3.7 veya üzeri
- App Store Connect API erişimi
- Google Play Console API erişimi
- OpenAI API anahtarı

### 2. Paket Kurulumu

```bash
pip install -r requirements.txt
```

### 3. API Anahtarları Hazırlama

#### App Store Connect
1. [App Store Connect](https://appstoreconnect.apple.com) hesabınıza giriş yapın
2. Users and Access > Keys bölümüne gidin
3. Yeni bir API anahtarı oluşturun
4. Key ID, Issuer ID ve .p8 dosyasını kaydedin

#### Google Play Console
1. [Google Play Console](https://play.google.com/console) hesabınıza giriş yapın
2. Setup > API access bölümüne gidin
3. Service account oluşturun ve JSON dosyasını indirin

#### OpenAI
1. [OpenAI](https://platform.openai.com) hesabınıza giriş yapın
2. API Keys bölümünden yeni anahtar oluşturun

## 📖 Kullanım

### Uygulamayı Başlatma

```bash
python main.py
```

### İlk Kurulum

1. **Kimlik Bilgileri Girişi**: İlk çalıştırmada API anahtarlarınızı girmeniz istenecek
2. **Proje Oluşturma**: Yeni bir proje oluşturun ve uygulama bilgilerini girin
3. **Hedef Diller Seçimi**: Çeviri yapılacak dilleri seçin

### Ana Menü Seçenekleri

1. **Yeni Proje Oluştur**: Yeni bir uygulama projesi oluşturun
2. **Proje Seç ve Yönet**: Mevcut projeleri yönetin
3. **Kimlik Bilgilerini Yeniden Yapılandır**: API anahtarlarını güncelleyin
4. **Çıkış**: Uygulamadan çıkın

### Proje Yönetimi

#### Proje Bilgilerini Göster
- Proje detaylarını, hedef dilleri ve çeviri durumunu görüntüler

#### Proje Yapılandırmasını Düzenle
- App Store App ID ve Version ID
- Play Store Package Name
- Hedef diller ekleme/çıkarma

#### Çeviri Oluştur
- Kaynak metinleri girin (açıklama, anahtar kelimeler, vb.)
- OpenAI ile otomatik çeviri yapın
- Çevirileri JSON dosyasına kaydedin

#### Çevirileri Yükle
- Oluşturulan çevirileri App Store ve Play Store'a yükleyin
- Mevcut çevirileri güncelleyin

#### Çevirileri Düzenle
- JSON dosyasındaki çevirileri manuel olarak düzenleyin
- Çeviri kalitesini kontrol edin

## 📁 Proje Yapısı

```
store_localization/
├── main.py                 # Ana uygulama dosyası
├── requirements.txt        # Python bağımlılıkları
├── README.md              # Bu dosya
└── projects/              # Proje dosyaları
    └── [proje_adı]/
        ├── project_info.json    # Proje yapılandırması
        └── translations.json    # Çeviri dosyası
```

## 🔧 Desteklenen Diller

### App Store Dilleri
- Arapça (ar-SA)
- Katalanca (ca)
- Çince Basitleştirilmiş (zh-Hans)
- Çince Geleneksel (zh-Hant)
- Hırvatça (hr)
- Çekçe (cs)
- Danca (da)
- Hollandaca (nl-NL)
- İngilizce (en-US, en-AU, en-CA, en-GB)
- Fince (fi)
- Fransızca (fr-FR, fr-CA)
- Almanca (de-DE)
- Yunanca (el)
- İbranice (he)
- Hintçe (hi)
- Macarca (hu)
- Endonezce (id)
- İtalyanca (it)
- Japonca (ja)
- Korece (ko)
- Malayca (ms)
- Norveççe (no)
- Lehçe (pl)
- Portekizce (pt-BR, pt-PT)
- Romence (ro)
- Rusça (ru)
- Slovakça (sk)
- İspanyolca (es-MX, es-ES)
- İsveççe (sv)
- Tayca (th)
- Türkçe (tr)
- Ukraynaca (uk)
- Vietnamca (vi)

### Play Store Dilleri
Play Store, App Store ile benzer dil desteği sunar.

## 📝 JSON Dosya Formatı

### project_info.json
```json
{
  "name": "Proje Adı",
  "created_at": "2024-01-01 12:00:00",
  "app_store": {
    "app_id": "1234567890",
    "version_id": "version_id_here"
  },
  "play_store": {
    "package_name": "com.example.app"
  },
  "source_language": "en-US",
  "target_languages": ["tr", "fr-FR", "de-DE"]
}
```

### translations.json
```json
{
  "app_store": {
    "tr": {
      "description": "Uygulama açıklaması",
      "keywords": "anahtar, kelimeler",
      "promotional_text": "Promosyon metni",
      "whats_new": "Yenilikler"
    }
  },
  "play_store": {
    "tr": {
      "full_description": "Uygulama açıklaması"
    }
  },
  "metadata": {
    "last_updated": "2024-01-01 12:00:00",
    "source_language": "en-US"
  }
}
```

## ⚠️ Önemli Notlar

1. **API Limitleri**: App Store ve Play Store API'ları rate limit'leri vardır
2. **Çeviri Kalitesi**: Otomatik çevirileri her zaman kontrol edin
3. **Yedekleme**: Önemli çevirileri yedekleyin
4. **Test**: Çevirileri yüklemeden önce test ortamında deneyin

## 🐛 Sorun Giderme

### Yaygın Hatalar

1. **API Bağlantı Hatası**
   - API anahtarlarınızı kontrol edin
   - İnternet bağlantınızı kontrol edin

2. **Çeviri Hatası**
   - OpenAI API anahtarınızı kontrol edin
   - API kredinizi kontrol edin

3. **Dosya Hatası**
   - Dosya izinlerini kontrol edin
   - Disk alanını kontrol edin

## 📞 Destek

Sorunlarınız için:
1. README dosyasını kontrol edin
2. Hata mesajlarını okuyun
3. API dokümantasyonlarını inceleyin

## 📄 Lisans

Bu proje MIT lisansı altında lisanslanmıştır. 