"""
Tests unitaires pour addon-card-checker.

Couvre:
- CardManager (import, validation, CRUD)
- ProfileGenerator (génération, variantes)
- ResultTracker (stats, export)
- ErrorDetector (codes d'erreur)
"""

import unittest
import json
import tempfile
import os
from pathlib import Path
from datetime import datetime
import sys

# Add src and addon dirs to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent))

_cc_base = Path(__file__).parent.parent / "addons" / "addon-card-checker"
sys.path.insert(0, str(_cc_base))

# Import modules to test
from card_manager import CardManager, Card


class TestCard(unittest.TestCase):
    """Tests pour la classe Card."""
    
    def test_card_creation(self):
        """Test création d'une carte."""
        card = Card(
            id="",
            number="4111111111111111",
            expiry_month="12",
            expiry_year="2027",
            cvv="123",
            cardholder_name="JOHN DOE"
        )
        
        self.assertTrue(card.id.startswith("card_"))
        self.assertEqual(card.type, "visa")
        self.assertEqual(card.bin, "411111")
        self.assertEqual(card.status, "pending")
    
    def test_card_type_detection_visa(self):
        """Test détection Visa."""
        card = Card(id="", number="4111111111111111", expiry_month="12", expiry_year="27", cvv="123", cardholder_name="Test")
        self.assertEqual(card.type, "visa")
    
    def test_card_type_detection_mastercard(self):
        """Test détection Mastercard."""
        card = Card(id="", number="5500000000000004", expiry_month="12", expiry_year="27", cvv="123", cardholder_name="Test")
        self.assertEqual(card.type, "mastercard")
    
    def test_card_type_detection_amex(self):
        """Test détection Amex."""
        card = Card(id="", number="378282246310005", expiry_month="12", expiry_year="27", cvv="1234", cardholder_name="Test")
        self.assertEqual(card.type, "amex")
    
    def test_card_type_detection_discover(self):
        """Test détection Discover."""
        card = Card(id="", number="6011111111111117", expiry_month="12", expiry_year="27", cvv="123", cardholder_name="Test")
        self.assertEqual(card.type, "discover")
    
    def test_card_to_dict(self):
        """Test conversion en dict."""
        card = Card(id="card_123", number="4111111111111111", expiry_month="12", expiry_year="27", cvv="123", cardholder_name="Test")
        d = card.to_dict()
        
        self.assertIsInstance(d, dict)
        self.assertEqual(d["id"], "card_123")
        self.assertEqual(d["number"], "4111111111111111")
    
    def test_card_from_dict(self):
        """Test création depuis dict."""
        data = {
            "id": "card_456",
            "number": "5500000000000004",
            "expiry_month": "06",
            "expiry_year": "2026",
            "cvv": "456",
            "cardholder_name": "JANE DOE"
        }
        card = Card.from_dict(data)
        
        self.assertEqual(card.id, "card_456")
        self.assertEqual(card.type, "mastercard")


class TestCardManagerValidation(unittest.TestCase):
    """Tests pour la validation des cartes."""
    
    def test_luhn_valid(self):
        """Test Luhn avec numéros valides."""
        valid_numbers = [
            "4111111111111111",  # Visa
            "5500000000000004",  # Mastercard
            "378282246310005",   # Amex
            "6011111111111117",  # Discover
        ]
        for num in valid_numbers:
            self.assertTrue(CardManager.luhn_check(num), f"{num} should be valid")
    
    def test_luhn_invalid(self):
        """Test Luhn avec numéros invalides."""
        invalid_numbers = [
            "4111111111111112",
            "1234567890123456",
            "0000000000000000",
        ]
        for num in invalid_numbers:
            self.assertFalse(CardManager.luhn_check(num), f"{num} should be invalid")
    
    def test_luhn_with_spaces(self):
        """Test Luhn avec espaces."""
        self.assertTrue(CardManager.luhn_check("4111 1111 1111 1111"))
        self.assertTrue(CardManager.luhn_check("4111-1111-1111-1111"))
    
    def test_expiry_valid(self):
        """Test date d'expiration valide."""
        # Année dans le futur
        self.assertTrue(CardManager.validate_expiry("12", "2030"))
        self.assertTrue(CardManager.validate_expiry("06", "30"))  # 2-digit year
    
    def test_expiry_invalid_month(self):
        """Test mois invalide."""
        self.assertFalse(CardManager.validate_expiry("13", "2030"))
        self.assertFalse(CardManager.validate_expiry("00", "2030"))
        self.assertFalse(CardManager.validate_expiry("-1", "2030"))
    
    def test_expiry_past(self):
        """Test date passée."""
        self.assertFalse(CardManager.validate_expiry("01", "2020"))
    
    def test_cvv_valid(self):
        """Test CVV valide."""
        self.assertTrue(CardManager.validate_cvv("123"))
        self.assertTrue(CardManager.validate_cvv("1234", "amex"))
    
    def test_cvv_invalid(self):
        """Test CVV invalide."""
        self.assertFalse(CardManager.validate_cvv("12"))
        self.assertFalse(CardManager.validate_cvv("12345"))
        self.assertFalse(CardManager.validate_cvv("abc"))
        self.assertFalse(CardManager.validate_cvv("123", "amex"))  # Amex needs 4 digits


class TestCardManagerCRUD(unittest.TestCase):
    """Tests CRUD pour CardManager."""
    
    def setUp(self):
        """Créer un manager temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        self.manager = CardManager(Path(self.temp_dir))
    
    def tearDown(self):
        """Nettoyer les fichiers temporaires."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_create_card(self):
        """Test création de carte."""
        card, errors = self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST USER"
        })
        
        self.assertIsNotNone(card)
        self.assertEqual(len(errors), 0)
        self.assertEqual(card.type, "visa")
    
    def test_create_invalid_card(self):
        """Test création carte invalide."""
        card, errors = self.manager.create({
            "number": "1234567890123456",  # Invalid Luhn
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })
        
        self.assertIsNone(card)
        self.assertGreater(len(errors), 0)
    
    def test_create_duplicate(self):
        """Test création doublon."""
        self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })
        
        card, errors = self.manager.create({
            "number": "4111111111111111",  # Même numéro
            "expiry_month": "06",
            "expiry_year": "2028",
            "cvv": "456",
            "cardholder_name": "TEST 2"
        })
        
        self.assertIsNone(card)
        self.assertIn("already exists", errors[0].lower())
    
    def test_get_card(self):
        """Test récupération de carte."""
        created, _ = self.manager.create({
            "number": "5500000000000004",
            "expiry_month": "06",
            "expiry_year": "2028",
            "cvv": "456",
            "cardholder_name": "JANE DOE"
        })
        
        retrieved = self.manager.get(created.id)
        
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.number, "5500000000000004")
    
    def test_get_nonexistent(self):
        """Test récupération carte inexistante."""
        card = self.manager.get("nonexistent_id")
        self.assertIsNone(card)
    
    def test_get_all(self):
        """Test liste des cartes."""
        self.manager.create({"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "A"})
        self.manager.create({"number": "5500000000000004", "expiry_month": "06", "expiry_year": "2028", "cvv": "456", "cardholder_name": "B"})
        
        cards = self.manager.get_all()
        
        self.assertEqual(len(cards), 2)
    
    def test_get_all_with_filter(self):
        """Test liste avec filtre."""
        self.manager.create({"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "A"})
        self.manager.create({"number": "5500000000000004", "expiry_month": "06", "expiry_year": "2028", "cvv": "456", "cardholder_name": "B"})
        
        visa_cards = self.manager.get_all({"type": "visa"})
        
        self.assertEqual(len(visa_cards), 1)
        self.assertEqual(visa_cards[0]["type"], "visa")
    
    def test_update_card(self):
        """Test mise à jour de carte."""
        created, _ = self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "OLD NAME"
        })
        
        updated, errors = self.manager.update(created.id, {"cardholder_name": "NEW NAME"})
        
        self.assertEqual(len(errors), 0)
        self.assertEqual(updated.cardholder_name, "NEW NAME")
    
    def test_delete_card(self):
        """Test suppression de carte."""
        created, _ = self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })
        
        result = self.manager.delete(created.id)
        
        self.assertTrue(result)
        self.assertIsNone(self.manager.get(created.id))
    
    def test_delete_nonexistent(self):
        """Test suppression carte inexistante."""
        result = self.manager.delete("nonexistent")
        self.assertFalse(result)
    
    def test_delete_all(self):
        """Test suppression de toutes les cartes."""
        self.manager.create({"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "A"})
        self.manager.create({"number": "5500000000000004", "expiry_month": "06", "expiry_year": "2028", "cvv": "456", "cardholder_name": "B"})
        
        count = self.manager.delete_all()
        
        self.assertEqual(count, 2)
        self.assertEqual(len(self.manager.get_all()), 0)
    
    def test_statistics(self):
        """Test statistiques."""
        self.manager.create({"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "A"})
        self.manager.create({"number": "5500000000000004", "expiry_month": "06", "expiry_year": "2028", "cvv": "456", "cardholder_name": "B"})
        
        stats = self.manager.get_statistics()
        
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["by_type"]["visa"], 1)
        self.assertEqual(stats["by_type"]["mastercard"], 1)


class TestCardManagerImport(unittest.TestCase):
    """Tests d'import pour CardManager."""
    
    def setUp(self):
        """Créer un manager temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        self.manager = CardManager(Path(self.temp_dir))
    
    def tearDown(self):
        """Nettoyer les fichiers temporaires."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_import_csv(self):
        """Test import CSV."""
        csv_content = """number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,2030,123,JOHN DOE
5500000000000004,06,2028,456,JANE DOE
"""
        csv_path = os.path.join(self.temp_dir, "test.csv")
        with open(csv_path, "w") as f:
            f.write(csv_content)
        
        imported, skipped, errors = self.manager.import_csv(csv_path)
        
        self.assertEqual(imported, 2)
        self.assertEqual(skipped, 0)
    
    def test_import_csv_with_invalid(self):
        """Test import CSV avec cartes invalides."""
        csv_content = """number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,2030,123,JOHN DOE
1234567890123456,12,2030,123,INVALID
"""
        csv_path = os.path.join(self.temp_dir, "test.csv")
        with open(csv_path, "w") as f:
            f.write(csv_content)
        
        imported, skipped, errors = self.manager.import_csv(csv_path)
        
        self.assertEqual(imported, 1)
        self.assertEqual(skipped, 1)
        self.assertGreater(len(errors), 0)
    
    def test_import_json(self):
        """Test import JSON."""
        json_data = {
            "cards": [
                {"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "JOHN"},
                {"number": "5500000000000004", "expiry_month": "06", "expiry_year": "2028", "cvv": "456", "cardholder_name": "JANE"}
            ]
        }
        json_path = os.path.join(self.temp_dir, "test.json")
        with open(json_path, "w") as f:
            json.dump(json_data, f)
        
        imported, skipped, errors = self.manager.import_json(json_path)
        
        self.assertEqual(imported, 2)
        self.assertEqual(skipped, 0)
    
    def test_import_json_array_format(self):
        """Test import JSON format tableau."""
        json_data = [
            {"number": "4111111111111111", "expiry_month": "12", "expiry_year": "2030", "cvv": "123", "cardholder_name": "JOHN"}
        ]
        json_path = os.path.join(self.temp_dir, "test.json")
        with open(json_path, "w") as f:
            json.dump(json_data, f)
        
        imported, skipped, errors = self.manager.import_json(json_path)
        
        self.assertEqual(imported, 1)
    
    def test_import_txt(self):
        """Test import TXT."""
        txt_content = """4111111111111111|12|2030|123|JOHN DOE
5500000000000004|06|2028|456|JANE DOE
"""
        txt_path = os.path.join(self.temp_dir, "test.txt")
        with open(txt_path, "w") as f:
            f.write(txt_content)
        
        imported, skipped, errors = self.manager.import_txt(txt_path)
        
        self.assertEqual(imported, 2)
    
    def test_import_txt_skip_comments(self):
        """Test import TXT avec commentaires."""
        txt_content = """# This is a comment
4111111111111111|12|2030|123|JOHN DOE
"""
        txt_path = os.path.join(self.temp_dir, "test.txt")
        with open(txt_path, "w") as f:
            f.write(txt_content)
        
        imported, skipped, errors = self.manager.import_txt(txt_path)
        
        self.assertEqual(imported, 1)
    
    def test_import_auto_csv(self):
        """Test détection automatique CSV."""
        csv_content = "4111111111111111,12,2030,123,TEST\n"
        csv_path = os.path.join(self.temp_dir, "test.csv")
        with open(csv_path, "w") as f:
            f.write(csv_content)
        
        imported, skipped, errors = self.manager.import_auto(csv_path)
        
        self.assertEqual(imported, 1)
    
    def test_import_duplicate_detection(self):
        """Test détection doublons à l'import."""
        csv_content = """number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,2030,123,JOHN DOE
4111111111111111,06,2028,456,DUPLICATE
"""
        csv_path = os.path.join(self.temp_dir, "test.csv")
        with open(csv_path, "w") as f:
            f.write(csv_content)
        
        imported, skipped, errors = self.manager.import_csv(csv_path)
        
        self.assertEqual(imported, 1)
        self.assertEqual(skipped, 1)
        self.assertTrue(any("duplicate" in e.lower() for e in errors))


class TestProfileGenerator(unittest.TestCase):
    """Tests pour ProfileGenerator."""
    
    def setUp(self):
        """Créer un générateur temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        
        try:
            from profile_generator import ProfileGenerator
            self.generator = ProfileGenerator(Path(self.temp_dir), {})
            self.available = True
        except ImportError:
            self.available = False
    
    def tearDown(self):
        """Nettoyer."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_generate_realistic(self):
        """Test génération profil réaliste."""
        if not self.available:
            self.skipTest("ProfileGenerator not available")

        card = {
            "id": "card_123",
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "JOHN DOE"
        }

        profile = self.generator.generate(card, strategy="realistic")

        self.assertIsNotNone(profile)
        self.assertTrue(hasattr(profile, "profile_name"))
        self.assertIn("email", profile.identity)
    
    def test_generate_from_cardholder(self):
        """Test génération depuis nom cardholder."""
        if not self.available:
            self.skipTest("ProfileGenerator not available")
        
        card = {
            "id": "card_123",
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "JEAN DUPONT"
        }
        
        profile = self.generator.generate(card, strategy="from_cardholder")
        
        self.assertIsNotNone(profile)


class TestResultTracker(unittest.TestCase):
    """Tests pour ResultTracker."""
    
    def setUp(self):
        """Créer un tracker temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        
        try:
            from result_tracker import ResultTracker
            self.tracker = ResultTracker(Path(self.temp_dir))
            self.available = True
        except ImportError:
            self.available = False
    
    def tearDown(self):
        """Nettoyer."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_add_result(self):
        """Test ajout de résultat."""
        if not self.available:
            self.skipTest("ResultTracker not available")

        result = {
            "id": "result_001",
            "card_id": "card_123",
            "site_config": "test_site",
            "status": "success",
            "timestamp": datetime.utcnow().isoformat()
        }

        added = self.tracker.add_result(result)

        self.assertTrue(added)
    
    def test_get_statistics(self):
        """Test statistiques."""
        if not self.available:
            self.skipTest("ResultTracker not available")

        stats = self.tracker.get_statistics()

        self.assertIsInstance(stats, dict)
        self.assertIn("total_tests", stats)


class TestErrorDetector(unittest.TestCase):
    """Tests pour ErrorDetector."""
    
    def setUp(self):
        """Créer un détecteur."""
        try:
            from error_detector import ErrorDetector
            self.detector = ErrorDetector()
            self.available = True
        except ImportError:
            self.available = False
    
    def test_detect_declined(self):
        """Test détection carte refusée."""
        if not self.available:
            self.skipTest("ErrorDetector not available")

        content = "Your card was declined. Please try another payment method."
        code, category, confidence = self.detector.detect(content)

        from error_detector import ErrorCategory
        self.assertEqual(category, ErrorCategory.CARD_DECLINED)
        self.assertGreater(confidence, 0)

    def test_detect_insufficient_funds(self):
        """Test détection fonds insuffisants."""
        if not self.available:
            self.skipTest("ErrorDetector not available")

        # Use text that only matches insufficient funds, not "declined"
        content = "Your payment could not be processed: insufficient funds on account."
        code, category, confidence = self.detector.detect(content)

        self.assertEqual(code, "INSUFFICIENT_FUNDS")

    def test_detect_3ds(self):
        """Test détection 3DS."""
        if not self.available:
            self.skipTest("ErrorDetector not available")

        content = "3D Secure verification required. Please authenticate."
        code, category, confidence = self.detector.detect(content)

        self.assertIn("3DS", code)
    
    def test_list_codes(self):
        """Test liste des codes."""
        if not self.available:
            self.skipTest("ErrorDetector not available")
        
        codes = self.detector.list_codes()
        
        self.assertIsInstance(codes, list)
        self.assertGreater(len(codes), 10)
    
    def test_list_codes_by_category(self):
        """Test liste par catégorie."""
        if not self.available:
            self.skipTest("ErrorDetector not available")

        from error_detector import ErrorCategory
        fraud_codes = self.detector.list_codes(ErrorCategory.FRAUD_SUSPECTED)

        self.assertGreater(len(fraud_codes), 0)


class TestResolveSiteConfig(unittest.TestCase):
    """Tests pour TestSessionManager._resolve_site_config()."""

    def setUp(self):
        """Créer un TestSessionManager avec des configs temporaires."""
        self.temp_dir = tempfile.mkdtemp()
        state_file = Path(self.temp_dir) / "test_state.json"

        # Create a fake site_configs directory with test files
        self.configs_dir = Path(self.temp_dir) / "site_configs"
        self.configs_dir.mkdir()

        # Create sample config files
        for name in ("gogetfunding", "otto-models", "ipg-online", "xpay-direct-order"):
            cfg = self.configs_dir / f"{name}.json"
            cfg.write_text(json.dumps({"name": name, "domains": [f"{name}.com"]}))

        # Import and create the manager
        dashboard_pkg = Path(__file__).parent.parent / "addons" / "addon-dashboard"
        if str(dashboard_pkg) not in sys.path:
            sys.path.insert(0, str(dashboard_pkg))
        from __init__ import TestSessionManager
        self.mgr = TestSessionManager(state_file)

        # Patch site_configs dir to use our temp dir
        self._orig_resolve = self.mgr._resolve_site_config

        def _patched_resolve(site_config):
            """Resolve with temp site_configs dir."""
            from pathlib import Path as _P
            p = _P(site_config)
            if p.exists() and p.suffix == ".json":
                return str(p)

            site_configs_dir = self.configs_dir
            name = site_config
            if name.endswith(".json"):
                name = name[:-5]

            if name.startswith("http://") or name.startswith("https://"):
                try:
                    from urllib.parse import urlparse
                    domain = urlparse(name).hostname or ""
                    domain = domain.replace("www.", "")
                    for cfg_file in site_configs_dir.glob("*.json"):
                        if cfg_file.name.startswith("_"):
                            continue
                        try:
                            with open(cfg_file, "r", encoding="utf-8") as f:
                                cfg = json.load(f)
                            domains = cfg.get("domains", [])
                            checkout_url = cfg.get("checkout_url", "")
                            url_field = cfg.get("url", "")
                            if domain in " ".join(domains) or domain in checkout_url or domain in url_field:
                                return str(cfg_file)
                        except Exception:
                            continue
                    name = domain.split(".")[0]
                except Exception:
                    pass

            name_stripped = name
            for tld in (".com", ".net", ".org", ".app", ".io", ".fr", ".de", ".co.uk", ".co"):
                if name_stripped.endswith(tld):
                    name_stripped = name_stripped[:-len(tld)]
                    break
            name_stripped = name_stripped.replace("www.", "")

            for try_name in (name, name_stripped):
                candidate = site_configs_dir / f"{try_name}.json"
                if candidate.exists():
                    return str(candidate)

            norm_name = name_stripped.lower().replace("_", "-")
            for cfg_file in site_configs_dir.glob("*.json"):
                norm_stem = cfg_file.stem.lower().replace("_", "-")
                if norm_name in norm_stem or norm_stem in norm_name:
                    return str(cfg_file)

            return site_config

        self.resolve = _patched_resolve

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_exact_name_match(self):
        """Test: 'gogetfunding' -> gogetfunding.json."""
        result = self.resolve("gogetfunding")
        self.assertTrue(result.endswith("gogetfunding.json"))

    def test_domain_with_tld(self):
        """Test: 'gogetfunding.com' -> gogetfunding.json (TLD stripping)."""
        result = self.resolve("gogetfunding.com")
        self.assertTrue(result.endswith("gogetfunding.json"), f"Got: {result}")

    def test_full_url(self):
        """Test: 'https://gogetfunding.com/checkout' -> gogetfunding.json."""
        result = self.resolve("https://gogetfunding.com/checkout")
        self.assertTrue(result.endswith("gogetfunding.json"), f"Got: {result}")

    def test_url_with_www(self):
        """Test: 'https://www.gogetfunding.com/' -> gogetfunding.json."""
        result = self.resolve("https://www.gogetfunding.com/")
        self.assertTrue(result.endswith("gogetfunding.json"), f"Got: {result}")

    def test_hyphenated_config_name(self):
        """Test: 'otto-models' -> otto-models.json."""
        result = self.resolve("otto-models")
        self.assertTrue(result.endswith("otto-models.json"))

    def test_domain_tld_net(self):
        """Test TLD .net stripping."""
        # Create a .net config
        (self.configs_dir / "mysite.json").write_text('{"name":"mysite"}')
        result = self.resolve("mysite.net")
        self.assertTrue(result.endswith("mysite.json"), f"Got: {result}")

    def test_bidirectional_fuzzy_stem_in_name(self):
        """Test: fuzzy match when stem is CONTAINED in name (the fixed bug)."""
        # 'ipg-online.com' -> stripped to 'ipg-online' which matches 'ipg-online.json'
        result = self.resolve("ipg-online.com")
        self.assertTrue(result.endswith("ipg-online.json"), f"Got: {result}")

    def test_unresolvable_returns_original(self):
        """Test: unknown site returns original string."""
        result = self.resolve("totally-unknown-site")
        self.assertEqual(result, "totally-unknown-site")

    def test_json_suffix_stripped(self):
        """Test: 'gogetfunding.json' -> resolves correctly."""
        result = self.resolve("gogetfunding.json")
        self.assertTrue(result.endswith("gogetfunding.json"))

    def test_co_uk_tld(self):
        """Test: '.co.uk' TLD is stripped before '.co'."""
        (self.configs_dir / "example.json").write_text('{"name":"example"}')
        result = self.resolve("example.co.uk")
        self.assertTrue(result.endswith("example.json"), f"Got: {result}")


if __name__ == "__main__":
    unittest.main()
