import jwt
import time
import sys
import os
import json
import requests
from typing import Dict, Any, List, Optional
from openai import OpenAI
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import argparse


class AppStoreConnect:
    BASE_URL = "https://api.appstoreconnect.apple.com/v1"

    def __init__(self, key_id: str, issuer_id: str, private_key: str):
        self.key_id = key_id
        self.issuer_id = issuer_id
        self.private_key = private_key

    def _generate_token(self) -> str:
        payload = {
            "iss": self.issuer_id,
            "exp": int(time.time()) + 1200,
            "aud": "appstoreconnect-v1"
        }
        headers = {
            "alg": "ES256",
            "kid": self.key_id,
            "typ": "JWT"
        }
        return jwt.encode(payload, self.private_key, algorithm="ES256", headers=headers)

    def _request(self, method: str, endpoint: str, params: Dict[str, Any] = None, data: Dict[str, Any] = None) -> Any:
        headers = {
            "Authorization": f"Bearer {self._generate_token()}",
            "Content-Type": "application/json"
        }
        url = f"{self.BASE_URL}/{endpoint}"
        
        response = requests.request(method, url, headers=headers, params=params, json=data)
        response.raise_for_status()
        return response.json()

    def get_apps(self) -> Any:
        return self._request("GET", "apps")

    def get_latest_app_store_version(self, app_id: str) -> str:
        response = self._request("GET", f"apps/{app_id}/appStoreVersions")
        versions = response.get("data", [])
        if versions:
            return versions[0]["id"]
        return None

    def get_app_store_version_localizations(self, version_id: str) -> Any:
        return self._request("GET", f"appStoreVersions/{version_id}/appStoreVersionLocalizations")

    def update_app_store_version_localization(self, localization_id: str,
                                            description: str = None,
                                            keywords: str = None,
                                            promotional_text: str = None,
                                            marketing_url: str = None,
                                            support_url: str = None,
                                            whats_new: str = None) -> Any:
        data = {
            "data": {
                "type": "appStoreVersionLocalizations",
                "id": localization_id,
                "attributes": {}
            }
        }

        if description is not None:
            data["data"]["attributes"]["description"] = description
        if keywords is not None:
            data["data"]["attributes"]["keywords"] = keywords
        if promotional_text is not None:
            data["data"]["attributes"]["promotionalText"] = promotional_text
        if marketing_url is not None:
            data["data"]["attributes"]["marketingUrl"] = marketing_url
        if support_url is not None:
            data["data"]["attributes"]["supportUrl"] = support_url
        if whats_new is not None:
            data["data"]["attributes"]["whatsNew"] = whats_new
        
        return self._request("PATCH", f"appStoreVersionLocalizations/{localization_id}", data=data)

    def create_app_store_version_localization(self, version_id: str, locale: str, 
                                            description: str, keywords: str = None,
                                            promotional_text: str = None,
                                            marketing_url: str = None,
                                            support_url: str = None,
                                            whats_new: str = None) -> Any:
        data = {
            "data": {
                "type": "appStoreVersionLocalizations",
                "attributes": {
                    "locale": locale,
                    "description": description
                },
                "relationships": {
                    "appStoreVersion": {
                        "data": {
                            "type": "appStoreVersions",
                            "id": version_id
                        }
                    }
                }
            }
        }

        optional_fields = {
            "keywords": keywords,
            "promotionalText": promotional_text,
            "marketingUrl": marketing_url,
            "supportUrl": support_url,
            "whatsNew": whats_new
        }

        for key, value in optional_fields.items():
            if value is not None:
                data["data"]["attributes"][key] = value

        return self._request("POST", "appStoreVersionLocalizations", data=data)


class PlayStoreConnect:
    def __init__(self, service_account_file: str):
        self.credentials = service_account.Credentials.from_service_account_file(
            service_account_file,
            scopes=['https://www.googleapis.com/auth/androidpublisher']
        )
        self.service = build('androidpublisher', 'v3', credentials=self.credentials)

    def get_app_listings(self, package_name: str) -> Dict[str, Any]:
        try:
            request = self.service.edits().listings().list(
                packageName=package_name,
                editId='0'
            )
            response = request.execute()
            return response
        except HttpError as e:
            print(self.t("error_getting_app_listings", error=e))
            return {}

    def update_listing(self, package_name: str, language: str, 
                      title: str = None, short_description: str = None, 
                      full_description: str = None) -> bool:
        try:
            listing_data = {}
            if title:
                listing_data['title'] = title
            if short_description:
                listing_data['shortDescription'] = short_description
            if full_description:
                listing_data['fullDescription'] = full_description

            request = self.service.edits().listings().update(
                packageName=package_name,
                language=language,
                editId='0',
                body=listing_data
            )
            response = request.execute()
            return True
        except HttpError as e:
            print(self.t("error_updating_listing", error=e))
            return False


class TranslationManager:
    def __init__(self, openai_api_key: str = None, model: str = "gpt-3.5-turbo"):
        self.client = OpenAI(api_key=openai_api_key) if openai_api_key else None
        self.model = model
        
        # App Store karakter limitleri
        self.app_store_limits = {
            "description": 4000,
            "keywords": 100,
            "promotional_text": 170,
            "whats_new": 4000,
            "app_name": 30,
            "subtitle": 30
        }
        
        # Play Store karakter limitleri
        self.play_store_limits = {
            "full_description": 4000,
            "short_description": 80,
            "title": 50
        }

    def translate_content(self, text: str, target_language: str, content_type: str = "description", is_keywords: bool = False) -> str:
        if not self.client:
            return text
        
        # Karakter limitini belirle
        if content_type in self.app_store_limits:
            char_limit = self.app_store_limits[content_type]
        elif content_type in self.play_store_limits:
            char_limit = self.play_store_limits[content_type]
        else:
            char_limit = 4000  # Varsayılan limit
        
        # Sistem mesajını optimize et
        system_message = self._create_optimized_system_message(target_language, content_type, char_limit, is_keywords)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": text}
                ],
                temperature=0.3,  # Daha tutarlı çeviriler için
                max_tokens=self._calculate_max_tokens(char_limit, target_language)
            )
            
            translated_text = response.choices[0].message.content.strip()
            
            # Çeviriyi optimize et ve karakter limitini kontrol et
            optimized_text = self._optimize_translation(translated_text, content_type, char_limit, target_language)
            
            return optimized_text
            
        except Exception as e:
            print(self.t("translation_error_general", error=e))
            return self._fallback_translation(text, target_language, char_limit)
    
    def _create_optimized_system_message(self, target_language: str, content_type: str, char_limit: int, is_keywords: bool) -> str:
        """Optimize edilmiş sistem mesajı oluştur"""
        
        # Dil bazlı özel talimatlar
        language_specific_instructions = {
            "tr": "Use natural Turkish expressions, avoid direct translations, consider Turkish app store trends.",
            "fr-FR": "Use formal French, maintain elegance, consider French app store preferences.",
            "fr-CA": "Use Canadian French, consider local terminology and expressions.",
            "de-DE": "Use formal German, maintain precision, consider German app store conventions.",
            "es-ES": "Use European Spanish, maintain formality, consider Spanish app store trends.",
            "es-MX": "Use Mexican Spanish, consider local expressions and cultural context.",
            "pt-BR": "Use Brazilian Portuguese, consider local terminology and expressions.",
            "pt-PT": "Use European Portuguese, maintain formality and precision.",
            "it": "Use natural Italian, maintain elegance, consider Italian app store preferences.",
            "ja": "Use natural Japanese, consider honorifics, maintain politeness levels.",
            "ko": "Use natural Korean, consider formality levels, maintain cultural sensitivity.",
            "zh-Hans": "Use simplified Chinese, maintain clarity, consider Chinese app store trends.",
            "zh-Hant": "Use traditional Chinese, maintain formality, consider cultural context.",
            "ar-SA": "Use formal Arabic, consider right-to-left text, maintain cultural sensitivity.",
            "ru": "Use natural Russian, maintain formality, consider Russian app store trends.",
            "pl": "Use natural Polish, maintain formality, consider Polish app store preferences.",
            "nl-NL": "Use Dutch, maintain clarity, consider Dutch app store conventions.",
            "sv": "Use Swedish, maintain formality, consider Swedish app store trends.",
            "da": "Use Danish, maintain clarity, consider Danish app store preferences.",
            "no": "Use Norwegian, maintain formality, consider Norwegian app store trends.",
            "fi": "Use Finnish, maintain clarity, consider Finnish app store preferences.",
            "hu": "Use Hungarian, maintain formality, consider Hungarian app store trends.",
            "cs": "Use Czech, maintain formality, consider Czech app store preferences.",
            "sk": "Use Slovak, maintain formality, consider Slovak app store trends.",
            "hr": "Use Croatian, maintain formality, consider Croatian app store preferences.",
            "ro": "Use Romanian, maintain formality, consider Romanian app store trends.",
            "bg": "Use Bulgarian, maintain formality, consider Bulgarian app store preferences.",
            "uk": "Use Ukrainian, maintain formality, consider Ukrainian app store trends.",
            "vi": "Use Vietnamese, maintain formality, consider Vietnamese app store preferences.",
            "th": "Use Thai, maintain politeness, consider Thai app store trends.",
            "id": "Use Indonesian, maintain formality, consider Indonesian app store preferences.",
            "ms": "Use Malay, maintain clarity, consider Malay app store trends.",
            "hi": "Use Hindi, maintain formality, consider Indian app store preferences.",
            "he": "Use Hebrew, consider right-to-left text, maintain cultural sensitivity.",
            "el": "Use Greek, maintain formality, consider Greek app store preferences.",
            "ca": "Use Catalan, maintain formality, consider Catalan app store preferences."
        }
        
        language_instruction = language_specific_instructions.get(target_language, "")
        
        base_message = f"You are a professional translator specializing in app store localization. Translate to {target_language}. {language_instruction}"
        
        if is_keywords:
            return (
                f"{base_message} "
                f"Translate keywords for app store optimization. "
                f"Rules: Maximum {char_limit} characters, comma-separated, no spaces after commas, "
                f"focus on high-search-volume terms, use app store SEO best practices, "
                f"avoid generic terms, prioritize specific app features."
            )
        
        content_specific_rules = {
            "description": (
                f"{base_message} "
                f"Translate app description. "
                f"Rules: Maximum {char_limit} characters, engaging and marketing-focused, "
                f"highlight key features, use compelling language, maintain app store SEO, "
                f"include call-to-action, avoid technical jargon unless necessary."
            ),
            "promotional_text": (
                f"{base_message} "
                f"Translate promotional text. "
                f"Rules: Maximum {char_limit} characters, compelling and concise, "
                f"focus on unique value proposition, use action words, "
                f"create urgency or excitement, avoid repetition."
            ),
            "whats_new": (
                f"{base_message} "
                f"Translate 'What's New' section. "
                f"Rules: Maximum {char_limit} characters, highlight new features, "
                f"use bullet points or short sentences, focus on user benefits, "
                f"maintain excitement about updates, be specific about improvements."
            ),
            "app_name": (
                f"{base_message} "
                f"Translate app name. "
                f"Rules: Maximum {char_limit} characters, memorable and brandable, "
                f"reflect app functionality, consider local cultural preferences, "
                f"avoid offensive terms, maintain brand consistency."
            ),
            "subtitle": (
                f"{base_message} "
                f"Translate app subtitle. "
                f"Rules: Maximum {char_limit} characters, descriptive and engaging, "
                f"complement app name, highlight main benefit, "
                f"use keywords naturally, avoid redundancy."
            )
        }
        
        return content_specific_rules.get(content_type, f"{base_message} Maximum {char_limit} characters.")
    
    def _calculate_max_tokens(self, char_limit: int, target_language: str) -> int:
        """Maksimum token sayısını hesapla"""
        # Ortalama olarak 1 token ≈ 4 karakter
        base_tokens = char_limit // 4
        
        # Dil bazlı ayarlamalar
        language_multipliers = {
            "zh-Hans": 1.5,  # Çince daha fazla token gerektirir
            "zh-Hant": 1.5,
            "ja": 1.3,       # Japonca
            "ko": 1.2,       # Korece
            "ar-SA": 1.1,    # Arapça
            "he": 1.1        # İbranice
        }
        
        multiplier = language_multipliers.get(target_language, 1.0)
        return int(base_tokens * multiplier)
    
    def _optimize_translation(self, text: str, content_type: str, char_limit: int, target_language: str) -> str:
        """Çeviriyi optimize et ve karakter limitini kontrol et"""
        
        # Temel temizlik
        text = text.strip()
        
        # Karakter sayısını kontrol et
        if len(text) <= char_limit:
            return text
        
        # Optimizasyon stratejileri
        if content_type == "keywords":
            return self._optimize_keywords(text, char_limit)
        elif content_type == "promotional_text":
            return self._optimize_promotional_text(text, char_limit)
        else:
            return self._optimize_general_text(text, char_limit, target_language)
    
    def _optimize_keywords(self, text: str, char_limit: int) -> str:
        """Anahtar kelimeleri optimize et"""
        # Virgülle ayrılmış kelimeleri al
        keywords = [kw.strip() for kw in text.split(',') if kw.strip()]
        
        # En önemli anahtar kelimeleri seç
        optimized_keywords = []
        current_length = 0
        
        for keyword in keywords:
            # Anahtar kelime uzunluğunu hesapla (virgül dahil)
            keyword_length = len(keyword) + (1 if optimized_keywords else 0)
            
            if current_length + keyword_length <= char_limit:
                optimized_keywords.append(keyword)
                current_length += keyword_length
            else:
                break
        
        return ','.join(optimized_keywords)
    
    def _optimize_promotional_text(self, text: str, char_limit: int) -> str:
        """Promosyon metnini optimize et"""
        if len(text) <= char_limit:
            return text
        
        # Cümleleri böl
        sentences = text.split('.')
        optimized_text = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # Cümle uzunluğunu kontrol et
            if len(optimized_text + sentence + '.') <= char_limit:
                optimized_text += sentence + '. '
            else:
                break
        
        return optimized_text.strip()
    
    def _optimize_general_text(self, text: str, char_limit: int, target_language: str) -> str:
        """Genel metinleri optimize et"""
        if len(text) <= char_limit:
            return text
        
        # Akıllı kısaltma stratejileri
        strategies = [
            self._truncate_by_sentences,
            self._truncate_by_words,
            self._truncate_by_characters
        ]
        
        for strategy in strategies:
            optimized = strategy(text, char_limit, target_language)
            if len(optimized) <= char_limit:
                return optimized
        
        # Son çare: karakter bazlı kısaltma
        return text[:char_limit-3] + "..."
    
    def _truncate_by_sentences(self, text: str, char_limit: int, target_language: str) -> str:
        """Cümle bazlı kısaltma"""
        # Dil bazlı cümle sonlandırıcıları
        sentence_endings = {
            "zh-Hans": ["。", "！", "？", ".", "!", "?"],
            "zh-Hant": ["。", "！", "？", ".", "!", "?"],
            "ja": ["。", "！", "？", ".", "!", "?"],
            "ko": ["。", "！", "？", ".", "!", "?"],
            "ar-SA": [".", "!", "?", "؟", "!"],
            "he": [".", "!", "?", "?", "!"]
        }
        
        endings = sentence_endings.get(target_language, [".", "!", "?"])
        
        # Cümleleri bul
        sentences = []
        current_sentence = ""
        
        for char in text:
            current_sentence += char
            if char in endings:
                sentences.append(current_sentence.strip())
                current_sentence = ""
        
        if current_sentence:
            sentences.append(current_sentence.strip())
        
        # Karakter limitine uygun cümleleri seç
        result = ""
        for sentence in sentences:
            if len(result + sentence + " ") <= char_limit:
                result += sentence + " "
            else:
                break
        
        return result.strip()
    
    def _truncate_by_words(self, text: str, char_limit: int, target_language: str) -> str:
        """Kelime bazlı kısaltma"""
        words = text.split()
        result = ""
        
        for word in words:
            if len(result + word + " ") <= char_limit:
                result += word + " "
            else:
                break
        
        return result.strip()
    
    def _truncate_by_characters(self, text: str, char_limit: int, target_language: str) -> str:
        """Karakter bazlı kısaltma"""
        return text[:char_limit-3] + "..."
    
    def _fallback_translation(self, text: str, target_language: str, char_limit: int) -> str:
        """Yedek çeviri stratejisi"""
        # Basit karakter bazlı kısaltma
        if len(text) > char_limit:
            return text[:char_limit-3] + "..."
        return text




class LocalizationApp:
    def __init__(self):
        self.target_languages = {
            "ar-SA": "Arabic",
            "ca": "Catalan",
            "zh-Hans": "Chinese (Simplified)",
            "zh-Hant": "Chinese (Traditional)",
            "hr": "Croatian",
            "cs": "Czech",
            "da": "Danish",
            "nl-NL": "Dutch",
            "en-AU": "English (Australia)",
            "en-US": "English (U.S)",
            "en-CA": "English (Canada)",
            "en-GB": "English (U.K.)",
            "fi": "Finnish",
            "fr-FR": "French",
            "fr-CA": "French (Canada)",
            "de-DE": "German",
            "el": "Greek",
            "he": "Hebrew",
            "hi": "Hindi",
            "hu": "Hungarian",
            "id": "Indonesian",
            "it": "Italian",
            "ja": "Japanese",
            "ko": "Korean",
            "ms": "Malay",
            "no": "Norwegian",
            "pl": "Polish",
            "pt-BR": "Portuguese (Brazil)",
            "pt-PT": "Portuguese (Portugal)",
            "ro": "Romanian",
            "ru": "Russian",
            "sk": "Slovak",
            "es-MX": "Spanish (Mexico)",
            "es-ES": "Spanish (Spain)",
            "sv": "Swedish",
            "th": "Thai",
            "tr": "Turkish",
            "uk": "Ukrainian",
            "vi": "Vietnamese"
        }
        
        self.app_store_client = None
        self.play_store_client = None
        self.translation_manager = None
        self.projects_dir = "projects"
        
        # Çok dilli mesaj sistemi
        self.messages = {}
        self.messages_dir = "messages"
        
        # Mesaj dosyalarını yükle
        self._load_messages()
        # Sistem dilini tespit et
        self.current_language = self._detect_system_language()
        
        # Dil seçimi için kullanıcıya sor
        # self._ask_language_preference()
    
    def _load_messages(self):
        """Mesaj dosyalarını yükle"""
        try:
            # Messages dizini yoksa oluştur
            if not os.path.exists(self.messages_dir):
                os.makedirs(self.messages_dir)
                print(self.t("messages_directory_created", dir=self.messages_dir))
                return
            
            # JSON dosyalarını tara
            for filename in os.listdir(self.messages_dir):
                if filename.endswith('.json'):
                    lang_code = filename.replace('.json', '')
                    file_path = os.path.join(self.messages_dir, filename)
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            self.messages[lang_code] = json.load(f)
                    except Exception as e:
                        print(e)
            
            # En az bir dil yüklenmiş olmalı
            if not self.messages:
                print("no_message_files")
                self._create_fallback_messages()
                
        except Exception as e:
            print(e)
            self._create_fallback_messages()
    
    def _create_fallback_messages(self):
        """Yedek mesajlar oluştur"""
        self.messages = {
            "en": {
                "welcome": "🏪 App Store & Play Store Translation Manager",
                "main_menu": "Main Menu",
                "new_project": "Create new project",
                "select_project": "Select and manage project",
                "reconfigure_credentials": "Reconfigure credentials",
                "exit": "Exit",
                "choice": "Your choice",
                "invalid_choice": "Invalid choice!",
                "goodbye": "👋 Goodbye!",
                "app_starting": "🚀 Starting App Store & Play Store Translation Manager...",
                "credentials_config_failed": "✗ Could not configure credentials!",
                "unexpected_error": "❌ An unexpected error occurred: ",
                "safe_shutdown": "Application shutting down safely...",
                "safe_termination": "👋 Application terminated safely. Goodbye!"
            }
        }
    
    def _detect_system_language(self) -> str:
        """Sistem dilini tespit et"""
        import locale
        try:
            # Sistem dilini al
            system_locale = locale.normalize(locale.getlocale()[0].split('_')[0])
            if system_locale:
                # Dil kodunu al (tr, en, fr, vb.)
                lang_code = system_locale.split('_')[0].lower()
                if lang_code in self.messages:
                    return lang_code
        except:
            pass
        
        # Varsayılan olarak İngilizce
        return "en"
    
    def t(self, key: str, **kwargs) -> str:
        """Çok dilli mesaj çevirisi"""
        if self.current_language in self.messages and key in self.messages[self.current_language]:
            message = self.messages[self.current_language][key]
            return message.format(**kwargs) if kwargs else message
        else:
            # Fallback: İngilizce
            if "en" in self.messages and key in self.messages["en"]:
                message = self.messages["en"][key]
                return message.format(**kwargs) if kwargs else message
            else:
                # Son çare: Anahtar döndür
                return key
    
    def reload_messages(self):
        """Mesaj dosyalarını yeniden yükle"""
        try:
            self.messages = {}
            self._load_messages()
            print(self.t("messages_reloaded"))
            return True
        except Exception as e:
            print(self.t("error_reloading_messages", error=e))
            return False
    
    def _ask_language_preference(self):
        """Kullanıcıya dil tercihi sor"""
        try:
            print(f"\n{self.t('language_selection')}")
            print(self.t("english_option"))
            print(self.t("turkish_option"))
            
            choice = input("Select language / Dil seçin (1-2, default: detected): ").strip()
            
            if choice == "1":
                self.current_language = "en"
                print(self.t("language_set_english"))
            elif choice == "2":
                self.current_language = "tr"
                print(self.t("language_set_turkish"))
            else:
                # Varsayılan olarak tespit edilen dil
                if self.current_language == "tr":
                    print(self.t("language_set_turkish"))
                else:
                    print(self.t("language_set_english"))
        
        except (KeyboardInterrupt, EOFError):
            # Kullanıcı iptal ederse varsayılan dil kullan
            pass
        except Exception:
            # Hata durumunda varsayılan dil kullan
            pass

    def setup_directories(self):
        if not os.path.exists(self.projects_dir):
            os.makedirs(self.projects_dir)

    def get_user_credentials(self):
        try:
            print(f"\n=== {self.t('credentials_title')} ===")
            
            # App Store bilgileri
            print(f"\n--- {self.t('app_store_title')} ---")
            use_app_store = input(self.t("use_app_store")).lower() == 'y'
            
            if use_app_store:
                api_key_id = input("API Key ID: ")
                issuer_id = input("Issuer ID: ")
                auth_key_path = input("Private Key dosya yolu: ")
                
                try:
                    with open(auth_key_path, "r") as file:
                        private_key = file.read()
                    self.app_store_client = AppStoreConnect(api_key_id, issuer_id, private_key)
                    print(self.t("connection_success"))
                except Exception as e:
                    print(self.t("connection_error") + str(e))
                    return False

            # Play Store bilgileri
            print(f"\n--- {self.t('play_store_title')} ---")
            use_play_store = input(self.t("use_play_store")).lower() == 'y'
            
            if use_play_store:
                service_account_path = input(self.t("service_account_path"))
                try:
                    self.play_store_client = PlayStoreConnect(service_account_path)
                    print(self.t("play_store_success"))
                except Exception as e:
                    print(self.t("play_store_error") + str(e))
                    return False

            # OpenAI API Key ve Model Seçimi
            print(f"\n--- {self.t('openai_title')} ---")
            openai_key = input(self.t("openai_key"))
            if openai_key:
                # GPT Model Seçimi
                print(f"\n--- {self.t('translation_model')} ---")
                available_models = {
                    "1": "gpt-3.5-turbo",
                    "2": "gpt-3.5-turbo-16k", 
                    "3": "gpt-4",
                    "4": "gpt-4-turbo",
                    "5": "gpt-4o",
                    "6": "gpt-4o-mini"
                }
                
                print(self.t("available_gpt_models"))
                for key, model in available_models.items():
                    print(self.t("model_option", key=key, model=model))
                
                model_choice = input(f"\n{self.t('model_selection')} (1-{len(available_models)}, varsayılan: 1): ").strip()
                if not model_choice:
                    model_choice = "1"
                
                selected_model = available_models.get(model_choice, "gpt-3.5-turbo")
                self.translation_manager = TranslationManager(openai_key, selected_model)
                print(self.t("connection_success_with_model", model=selected_model))
            else:
                print(self.t("openai_warning"))

            return True
        
        except KeyboardInterrupt:
            print(f"\n\n{self.t('credentials_cancelled')}")
            return False
        except EOFError:
            print(f"\n\n{self.t('credentials_cancelled')}")
            return False
        except Exception as e:
            print(f"\n{self.t('credentials_error')}{e}")
            return False

    def create_new_project(self):
        try:
            print(f"\n{self.t('new_project_creation')}")
            
            project_name = input(self.t("project_name"))
            if not project_name.strip():
                print(self.t("project_name_empty"))
                return None
            
            project_dir = os.path.join(self.projects_dir, project_name)
            
            if os.path.exists(project_dir):
                print(self.t("project_exists", name=project_name))
                return None
            
            os.makedirs(project_dir)
            
            # Proje bilgilerini kaydet
            project_info = {
                "name": project_name,
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "app_store": {
                    "app_id": "",
                    "version_id": ""
                },
                "play_store": {
                    "package_name": ""
                },
                "source_language": "en-US",
                "target_languages": [],
                "translation_model": "gpt-3.5-turbo"
            }
            
            with open(os.path.join(project_dir, "project_info.json"), "w", encoding="utf-8") as f:
                json.dump(project_info, f, indent=2, ensure_ascii=False)
            
            print(self.t("project_created", name=project_name))
            return project_name
        
        except KeyboardInterrupt:
            print(f"\n\n{self.t('project_creation_cancelled')}")
            return None
        except EOFError:
            print(f"\n\n{self.t('project_creation_cancelled')}")
            return None
        except Exception as e:
            print(f"\n{self.t('project_creation_error')}{e}")
            return None

    def select_project(self):
        try:
            if not os.path.exists(self.projects_dir):
                print(self.t("no_projects"))
                return None
            
            projects = [d for d in os.listdir(self.projects_dir) 
                       if os.path.isdir(os.path.join(self.projects_dir, d))]
            
            if not projects:
                print(self.t("no_projects"))
                return None
            
            print(f"\n{self.t('existing_projects')}")
            for i, project in enumerate(projects, 1):
                print(self.t("project_option", i=i, project=project))
            
            try:
                choice = int(input(f"\n{self.t('select_project_prompt')} (1-{len(projects)}): ")) - 1
                if 0 <= choice < len(projects):
                    return projects[choice]
            except ValueError:
                print(self.t("invalid_choice_message"))
                return None
            
            print(self.t("invalid_choice_message"))
            return None
        
        except KeyboardInterrupt:
            print(f"\n\n{self.t('project_selection_cancelled')}")
            return None
        except EOFError:
            print(f"\n\n{self.t('project_selection_cancelled')}")
            return None
        except Exception as e:
            print(f"\n{self.t('project_selection_error')}{e}")
            return None

    def configure_project(self, project_name: str):
        try:
            project_dir = os.path.join(self.projects_dir, project_name)
            project_info_path = os.path.join(project_dir, "project_info.json")
            
            with open(project_info_path, "r", encoding="utf-8") as f:
                project_info = json.load(f)
            
            print(self.t("project_configuration", name=project_name))
            
            # App Store bilgileri
            if self.app_store_client:
                print(f"\n--- {self.t('app_store_info')} ---")
                app_id = input(f"App ID (mevcut: {project_info['app_store']['app_id']}): ")
                if app_id:
                    project_info['app_store']['app_id'] = app_id
                    
                    try:
                        version_id = self.app_store_client.get_latest_app_store_version(app_id)
                        if version_id:
                            project_info['app_store']['version_id'] = version_id
                            print(self.t("version_id_success", id=version_id))
                        else:
                            print(self.t("version_not_found"))
                    except Exception as e:
                        print(self.t("app_store_error") + str(e))
                        
                        # Play Store bilgileri
                        if self.play_store_client:
                            print("\n--- Play Store Bilgileri ---")
                            package_name = input(f"Package Name (mevcut: {project_info['play_store']['package_name']}): ")
                            if package_name:
                                project_info['play_store']['package_name'] = package_name
                        
                        # Hedef diller
                        print("\n--- Hedef Diller ---")
                        print("Mevcut hedef diller:")
                        for lang in project_info['target_languages']:
                            print(f"  - {lang}")
                        
                        add_languages = input("\nYeni dil eklemek istiyor musunuz? (y/n): ").lower() == 'y'
                        if add_languages:
                            print("\nKullanılabilir diller:")
                            for i, (code, name) in enumerate(self.target_languages.items(), 1):
                                print(f"{i:2d}. {name} ({code})")
                            
                            try:
                                choices = input("Dil kodlarını virgülle ayırarak girin (örn: tr,fr-FR,de-DE): ").split(',')
                                for choice in choices:
                                    choice = choice.strip()
                                    if choice in self.target_languages and choice not in project_info['target_languages']:
                                        project_info['target_languages'].append(choice)
                                        print(f"✓ {self.target_languages[choice]} eklendi")
                                    elif choice in project_info['target_languages']:
                                        print(f"⚠ {choice} zaten mevcut")
                                    else:
                                        print(f"✗ {choice} geçersiz dil kodu")
                            except Exception as e:
                                print(f"✗ Dil ekleme hatası: {e}")
                        
                        # Çeviri Modeli
                        if self.translation_manager:
                            print("\n--- Çeviri Modeli ---")
                            print(f"Mevcut model: {project_info.get('translation_model', 'gpt-3.5-turbo')}")
                            
                            change_model = input("Çeviri modelini değiştirmek istiyor musunuz? (y/n): ").lower() == 'y'
                            if change_model:
                                available_models = {
                                    "1": "gpt-3.5-turbo",
                                    "2": "gpt-3.5-turbo-16k", 
                                    "3": "gpt-4",
                                    "4": "gpt-4-turbo",
                                    "5": "gpt-4o",
                                    "6": "gpt-4o-mini"
                                }
                                
                                print("Kullanılabilir GPT modelleri:")
                                for key, model in available_models.items():
                                    print(f"{key}. {model}")
                                
                                model_choice = input(f"\nModel seçin (1-{len(available_models)}, varsayılan: 1): ").strip()
                                if not model_choice:
                                    model_choice = "1"
                                
                                selected_model = available_models.get(model_choice, "gpt-3.5-turbo")
                                project_info['translation_model'] = selected_model
                                self.translation_manager.model = selected_model
                                print(f"✓ Çeviri modeli {selected_model} olarak güncellendi!")
                        
                        # Proje bilgilerini kaydet
                        with open(project_info_path, "w", encoding="utf-8") as f:
                            json.dump(project_info, f, indent=2, ensure_ascii=False)
                        
                        print("✓ Proje yapılandırması kaydedildi!")
        
        except KeyboardInterrupt:
            print("\n\n👋 Proje yapılandırması iptal edildi.")
        except EOFError:
            print("\n\n👋 Proje yapılandırması iptal edildi.")
        except Exception as e:
            print(f"\n❌ Proje yapılandırma hatası: {e}")

    def load_translations(self, project_name: str) -> Dict[str, Any]:
        project_dir = os.path.join(self.projects_dir, project_name)
        translations_file = os.path.join(project_dir, "translations.json")
        
        if os.path.exists(translations_file):
            with open(translations_file, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            return {
                "app_store": {},
                "play_store": {},
                "metadata": {
                    "last_updated": "",
                    "source_language": "en-US"
                }
            }

    def save_translations(self, project_name: str, translations: Dict[str, Any]):
        project_dir = os.path.join(self.projects_dir, project_name)
        translations_file = os.path.join(project_dir, "translations.json")
        
        translations["metadata"]["last_updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        
        with open(translations_file, "w", encoding="utf-8") as f:
            json.dump(translations, f, indent=2, ensure_ascii=False)

    def create_translations(self, project_name: str):
        try:
            project_dir = os.path.join(self.projects_dir, project_name)
            project_info_path = os.path.join(project_dir, "project_info.json")
            
            with open(project_info_path, "r", encoding="utf-8") as f:
                project_info = json.load(f)
            
            print(self.t("translation_creation", name=project_name))
            print(self.t("model_being_used", model=self.translation_manager.model))
            
            if not self.translation_manager:
                print(self.t("openai_required"))
                return
            
            # Kaynak metinleri al
            print(f"\n--- {self.t('source_texts_section')} ---")
            source_description = input(self.t("app_description"))
            if not source_description.strip():
                print(self.t("app_description_empty"))
                return
            
            source_keywords = input(self.t("keywords"))
            source_promotional = input(self.t("promotional_text"))
            source_whats_new = input(self.t("whats_new"))
            
            translations = self.load_translations(project_name)
            
            # App Store çevirileri
            if self.app_store_client and project_info['app_store']['app_id']:
                print(f"\n--- {self.t('app_store_translations_creating')} ---")
                translations["app_store"] = {}
                
                for locale in project_info['target_languages']:
                    language_name = self.target_languages.get(locale, locale)
                    print(self.t("translating", language=language_name, locale=locale))
                    
                    try:
                        translated_description = self.translation_manager.translate_content(
                            source_description, language_name, "description"
                        )
                        translated_keywords = self.translation_manager.translate_content(
                            source_keywords, language_name, "keywords", is_keywords=True
                        )
                        
                        translated_promotional = None
                        if source_promotional:
                            translated_promotional = self.translation_manager.translate_content(
                                source_promotional, language_name, "promotional_text"
                            )
                        
                        translated_whats_new = None
                        if source_whats_new:
                            translated_whats_new = self.translation_manager.translate_content(
                                source_whats_new, language_name, "whats_new"
                            )
                            
                            translations["app_store"][locale] = {
                                "description": translated_description,
                                "keywords": translated_keywords,
                                "promotional_text": translated_promotional,
                                "whats_new": translated_whats_new
                            }
                        
                        # Karakter sayısı raporu
                        self._print_character_report(language_name, locale, "app_store", translations["app_store"][locale])
                        
                        print(self.t("translation_completed", language=language_name))
                        
                    except Exception as e:
                        print(self.t("translation_error", language=language_name) + str(e))
                    
                    time.sleep(1)  # API rate limit
            
            # Play Store çevirileri
            if self.play_store_client and project_info['play_store']['package_name']:
                print(f"\n--- {self.t('play_store_translations_creating')} ---")
                translations["play_store"] = {}
                
                for locale in project_info['target_languages']:
                    language_name = self.target_languages.get(locale, locale)
                    print(self.t("translating", language=language_name, locale=locale))
                    
                    try:
                        translated_description = self.translation_manager.translate_content(
                            source_description, language_name, "full_description"
                        )
                            
                        translations["play_store"][locale] = {
                            "full_description": translated_description
                        }
                        
                        # Karakter sayısı raporu
                        self._print_character_report(language_name, locale, "play_store", translations["play_store"][locale])
                        
                        print(self.t("translation_completed", language=language_name))
                        
                    except Exception as e:
                        print(self.t("translation_error", language=language_name) + str(e))
                    
                    time.sleep(1)  # API rate limit
            
            # Çevirileri kaydet
            self.save_translations(project_name, translations)
            print(self.t("translations_saved_to_file", name=project_name))
    
        except KeyboardInterrupt:
            print(f"\n\n{self.t('translation_creation_cancelled')}")
        except EOFError:
            print(f"\n\n{self.t('translation_creation_cancelled')}")
        except Exception as e:
            print(f"\n{self.t('translation_creation_error')}{e}")

def _print_character_report(self, language_name: str, locale: str, platform: str, translations: Dict[str, Any]):
    """Karakter sayısı raporu yazdır"""
    print(f"\n📊 {language_name} {self.t('character_report')} ({platform}):")
    
    if platform == "app_store":
        limits = self.translation_manager.app_store_limits
        for field, value in translations.items():
            if value and field in limits:
                char_count = len(value)
                limit = limits[field]
                status = "✅" if char_count <= limit else "⚠️"
                percentage = (char_count / limit) * 100
                print(f"  {self.t('character_count', field=field, count=char_count, limit=limit, percentage=percentage, status=status)}")
    
    elif platform == "play_store":
        limits = self.translation_manager.play_store_limits
        for field, value in translations.items():
            if value and field in limits:
                char_count = len(value)
                limit = limits[field]
                status = "✅" if char_count <= limit else "⚠️"
                percentage = (char_count / limit) * 100
                print(f"  {self.t('character_count', field=field, count=char_count, limit=limit, percentage=percentage, status=status)}")

    def upload_translations(self, project_name: str):
        try:
            project_dir = os.path.join(self.projects_dir, project_name)
            project_info_path = os.path.join(project_dir, "project_info.json")
            
            with open(project_info_path, "r", encoding="utf-8") as f:
                project_info = json.load(f)
            
            translations = self.load_translations(project_name)
            
            if not translations["app_store"] and not translations["play_store"]:
                print(self.t("no_translations"))
                return
            
            print(self.t("upload_title_with_name", name=project_name))
            
            # App Store yükleme
            if self.app_store_client and project_info['app_store']['app_id'] and translations["app_store"]:
                print(f"\n--- {self.t('uploading_to_app_store')} ---")
                
                try:
                    version_id = project_info['app_store']['version_id']
                    localizations = self.app_store_client.get_app_store_version_localizations(version_id).get("data", [])
                    
                    existing_locales = {loc["attributes"]["locale"]: loc["id"] for loc in localizations}
                    
                    for locale, translation_data in translations["app_store"].items():
                        language_name = self.target_languages.get(locale, locale)
                        print(self.t("uploading_language", language=language_name, locale=locale))
                        
                        try:
                            if locale in existing_locales:
                                # Mevcut çeviriyi güncelle
                                response = self.app_store_client.update_app_store_version_localization(
                                    localization_id=existing_locales[locale],
                                    description=translation_data.get("description"),
                                    keywords=translation_data.get("keywords"),
                                    promotional_text=translation_data.get("promotional_text"),
                                    whats_new=translation_data.get("whats_new")
                                )
                                print(self.t("language_updated", language=language_name))
                            else:
                                # Yeni çeviri oluştur
                                response = self.app_store_client.create_app_store_version_localization(
                                    version_id=version_id,
                                    locale=locale,
                                    description=translation_data.get("description"),
                                    keywords=translation_data.get("keywords"),
                                    promotional_text=translation_data.get("promotional_text"),
                                    whats_new=translation_data.get("whats_new")
                                )
                                print(self.t("language_created", language=language_name))
                        
                        except Exception as e:
                            print(self.t("upload_error_for_language", language=language_name, error=e))
                        
                        time.sleep(1)  # API rate limit
                
                except Exception as e:
                    print(self.t("app_store_upload_error", error=e))
            
            # Play Store yükleme
            if self.play_store_client and project_info['play_store']['package_name'] and translations["play_store"]:
                print(f"\n--- {self.t('uploading_to_play_store')} ---")
                
                for locale, translation_data in translations["play_store"].items():
                    language_name = self.target_languages.get(locale, locale)
                    print(self.t("uploading_language", language=language_name, locale=locale))
                    
                    try:
                        success = self.play_store_client.update_listing(
                            package_name=project_info['play_store']['package_name'],
                            language=locale,
                            full_description=translation_data.get("full_description")
                        )
                        
                        if success:
                            print(self.t("language_updated", language=language_name))
                        else:
                            print(self.t("upload_success", language=language_name))
                    
                    except Exception as e:
                        print(self.t("upload_error_for_language", language=language_name, error=e))
                    
                    time.sleep(1)  # API rate limit
            
            print(self.t("upload_completed_success"))
        
        except KeyboardInterrupt:
            print(f"\n\n{self.t('upload_cancelled')}")
        except EOFError:
            print(f"\n\n{self.t('upload_cancelled')}")
        except Exception as e:
            print(f"\n{self.t('upload_error_general')}{e}")

    def show_project_info(self, project_name: str):
        project_dir = os.path.join(self.projects_dir, project_name)
        project_info_path = os.path.join(project_dir, "project_info.json")
        
        with open(project_info_path, "r", encoding="utf-8") as f:
            project_info = json.load(f)
        
        translations = self.load_translations(project_name)
        
        print(f"\n=== '{project_name}' Proje Bilgileri ===")
        print(f"Oluşturulma: {project_info['created_at']}")
        print(f"Kaynak dil: {project_info['source_language']}")
        
        if project_info['app_store']['app_id']:
            print(f"\nApp Store:")
            print(f"  App ID: {project_info['app_store']['app_id']}")
            print(f"  Version ID: {project_info['app_store']['version_id']}")
            print(f"  Çeviri sayısı: {len(translations.get('app_store', {}))}")
        
        if project_info['play_store']['package_name']:
            print(f"\nPlay Store:")
            print(f"  Package Name: {project_info['play_store']['package_name']}")
            print(f"  Çeviri sayısı: {len(translations.get('play_store', {}))}")
        
        print(f"\nHedef diller ({len(project_info['target_languages'])}):")
        for locale in project_info['target_languages']:
            language_name = self.target_languages.get(locale, locale)
            print(f"  - {language_name} ({locale})")
        
        if 'translation_model' in project_info:
            print(f"\nÇeviri modeli: {project_info['translation_model']}")
        
        if translations["metadata"]["last_updated"]:
            print(f"\nSon güncelleme: {translations['metadata']['last_updated']}")

    def main_menu(self):
        while True:
            try:
                print("\n" + "="*50)
                print(self.t("welcome"))
                print("="*50)
                print("1. " + self.t("new_project"))
                print("2. " + self.t("select_project"))
                print("3. " + self.t("reconfigure_credentials"))
                print("4. Reload messages")
                print("5. " + self.t("exit"))
                
                choice = input(f"\n{self.t('choice')} (1-5): ")
                
                if choice == "1":
                    project_name = self.create_new_project()
                    if project_name:
                        self.configure_project(project_name)
                
                elif choice == "2":
                    project_name = self.select_project()
                    if project_name:
                        self.project_menu(project_name)
                
                elif choice == "3":
                    self.get_user_credentials()
                
                elif choice == "4":
                    self.reload_messages()
                
                elif choice == "5":
                    print(self.t("goodbye"))
                    break
                
                else:
                    print(self.t("invalid_choice"))
            
            except KeyboardInterrupt:
                print(f"\n\n{self.t('safe_termination')}")
                sys.exit(0)
            except EOFError:
                print(f"\n\n{self.t('safe_termination')}")
                sys.exit(0)
            except Exception as e:
                print(f"\n{self.t('menu_error')}{e}")
                print(self.t("returning_to_main"))
                continue

    def project_menu(self, project_name: str):
        while True:
            try:
                print(f"\n" + "="*50)
                print(f"📁 '{project_name}' {self.t('project_info_title')}")
                print("="*50)
                print("1. " + self.t("project_info_title"))
                print("2. " + self.t("project_config_title"))
                print("3. " + self.t("translation_creation_title"))
                print("4. " + self.t("upload_title"))
                print("5. " + self.t("edit_title"))
                print("6. " + self.t("main_menu"))
                
                choice = input(f"\n{self.t('choice')} (1-6): ")
                
                if choice == "1":
                    self.show_project_info(project_name)
                
                elif choice == "2":
                    self.configure_project(project_name)
                
                elif choice == "3":
                    self.create_translations(project_name)
                
                elif choice == "4":
                    self.upload_translations(project_name)
                
                elif choice == "5":
                    self.edit_translations(project_name)
                
                elif choice == "6":
                    break
                
                else:
                    print(self.t("invalid_choice"))
            
            except KeyboardInterrupt:
                print(f"\n\n{self.t('exiting_project')}")
                break
            except EOFError:
                print(f"\n\n{self.t('exiting_project')}")
                break
            except Exception as e:
                print(f"\n{self.t('project_menu_error')}{e}")
                print(self.t("returning_to_project"))
                continue

    def edit_translations(self, project_name: str):
        try:
            translations = self.load_translations(project_name)
            
            if not translations["app_store"] and not translations["play_store"]:
                print("✗ Düzenlenecek çeviri bulunamadı!")
                return
            
            print(f"\n=== '{project_name}' Çeviri Düzenleme ===")
            print("1. App Store çevirileri")
            print("2. Play Store çevirileri")
            
            choice = input("\nSeçiminiz (1-2): ")
            
            if choice == "1" and translations["app_store"]:
                self.edit_app_store_translations(project_name, translations)
            elif choice == "2" and translations["play_store"]:
                self.edit_play_store_translations(project_name, translations)
            else:
                print("Geçersiz seçim veya çeviri bulunamadı!")
        
        except KeyboardInterrupt:
            print("\n\n👋 Çeviri düzenleme iptal edildi.")
        except EOFError:
            print("\n\n👋 Çeviri düzenleme iptal edildi.")
        except Exception as e:
            print(f"\n❌ Çeviri düzenleme hatası: {e}")

    def edit_app_store_translations(self, project_name: str, translations: Dict[str, Any]):
        try:
            print("\n--- App Store Çevirileri Düzenleme ---")
            
            locales = list(translations["app_store"].keys())
            for i, locale in enumerate(locales, 1):
                language_name = self.target_languages.get(locale, locale)
                print(f"{i}. {language_name} ({locale})")
            
            try:
                choice = int(input(f"\nDüzenlenecek dil seçin (1-{len(locales)}): ")) - 1
                if 0 <= choice < len(locales):
                    locale = locales[choice]
                    language_name = self.target_languages.get(locale, locale)
                    
                    print(f"\n--- {language_name} Düzenleme ---")
                    translation_data = translations["app_store"][locale]
                    
                    print(f"Mevcut açıklama: {translation_data.get('description', 'Yok')}")
                    new_description = input("Yeni açıklama (değiştirmek istemiyorsanız Enter): ")
                    if new_description:
                        translation_data['description'] = new_description
                    
                    print(f"Mevcut anahtar kelimeler: {translation_data.get('keywords', 'Yok')}")
                    new_keywords = input("Yeni anahtar kelimeler (değiştirmek istemiyorsanız Enter): ")
                    if new_keywords:
                        translation_data['keywords'] = new_keywords
                    
                    print(f"Mevcut promosyon metni: {translation_data.get('promotional_text', 'Yok')}")
                    new_promotional = input("Yeni promosyon metni (değiştirmek istemiyorsanız Enter): ")
                    if new_promotional:
                        translation_data['promotional_text'] = new_promotional
                    
                    print(f"Mevcut yenilikler: {translation_data.get('whats_new', 'Yok')}")
                    new_whats_new = input("Yeni yenilikler (değiştirmek istemiyorsanız Enter): ")
                    if new_whats_new:
                        translation_data['whats_new'] = new_whats_new
                    
                    self.save_translations(project_name, translations)
                    print("✓ Çeviri güncellendi!")
                else:
                    print("Geçersiz seçim!")
            
            except ValueError:
                print("Geçersiz seçim!")
        
        except KeyboardInterrupt:
            print("\n\n👋 App Store çeviri düzenleme iptal edildi.")
        except EOFError:
            print("\n\n👋 App Store çeviri düzenleme iptal edildi.")
        except Exception as e:
            print(f"\n❌ App Store çeviri düzenleme hatası: {e}")

    def edit_play_store_translations(self, project_name: str, translations: Dict[str, Any]):
        try:
            print("\n--- Play Store Çevirileri Düzenleme ---")
            
            locales = list(translations["play_store"].keys())
            for i, locale in enumerate(locales, 1):
                language_name = self.target_languages.get(locale, locale)
                print(f"{i}. {language_name} ({locale})")
            
            try:
                choice = int(input(f"\nDüzenlenecek dil seçin (1-{len(locales)}): ")) - 1
                if 0 <= choice < len(locales):
                    locale = locales[choice]
                    language_name = self.target_languages.get(locale, locale)
                    
                    print(f"\n--- {language_name} Düzenleme ---")
                    translation_data = translations["play_store"][locale]
                    
                    print(f"Mevcut açıklama: {translation_data.get('full_description', 'Yok')}")
                    new_description = input("Yeni açıklama (değiştirmek istemiyorsanız Enter): ")
                    if new_description:
                        translation_data['full_description'] = new_description
                    
                    self.save_translations(project_name, translations)
                    print("✓ Çeviri güncellendi!")
                else:
                    print("Geçersiz seçim!")
            
            except ValueError:
                print("Geçersiz seçim!")
        
        except KeyboardInterrupt:
            print("\n\n👋 Play Store çeviri düzenleme iptal edildi.")
        except EOFError:
            print("\n\n👋 Play Store çeviri düzenleme iptal edildi.")
        except Exception as e:
            print(f"\n❌ Play Store çeviri düzenleme hatası: {e}")


def main():
    app = LocalizationApp()
    try:
        print(app.t("app_starting"))
        
        app.setup_directories()
        
        if not app.get_user_credentials():
            print(app.t("credentials_config_failed"))
            return
        
        app.main_menu()
    
    except KeyboardInterrupt:
        print(f"\n\n{app.t('safe_termination')}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{app.t('unexpected_error')}{e}")
        print(app.t("safe_shutdown"))
        sys.exit(1)


if __name__ == "__main__":
    main()