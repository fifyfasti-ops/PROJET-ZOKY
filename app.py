from flask import Flask, request
import requests
from datetime import datetime
from threading import Lock
import json, os, re

try:
    from deep_translator import GoogleTranslator
    TRANSLATION_ENABLED = True
except:
    TRANSLATION_ENABLED = False

app = Flask(__name__)

VERIFY_TOKEN = "legion2024"
ACCESS_TOKEN = "EAAN31I7ylZC8BTCwkL7mDLaEjlVtzJUFnFTxcZCZBjMEDtXuUrZAZB2zx8FFzQZA7GugeKsgTSdGzzzZBVZA9fUf8UgE9XNvp2ZBVKEBZBfq8xZB4iXMuRrO9SvgjR5oN9s67asZAkWc2QUJwr7sDpAbgv3Wgb1A9SPZAO6MAE9ftWZCwGWTCDOKwPwSGCe193R1mkAteW7bggk8WZBfOym6mZCYxyZBCgjVq8LN6GEBaZCd2x0a6dXeNVEaXq6EGA2FqOs7AgtWWBqG52wnAo65VLdFSaDCkvO7CADAZDZD"
PHONE_NUMBER_ID = "1407191805816885"

ADMIN_NUMBERS = ["261332603059"]
BOT_ENABLED = True

lock = Lock()
pending_translations = {}
message_logs = []
blocked_numbers = set()
LOG_FILE = "logs_legion.json"

def load_logs():
    global message_logs, blocked_numbers
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                message_logs = data.get("logs", [])
                blocked_numbers = set(data.get("blocked", []))
        except: pass

def save_logs():
    try:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump({"logs": message_logs[-1000:], "blocked": list(blocked_numbers)}, f, ensure_ascii=False, indent=2)
    except: pass

load_logs()

# ==================== LES 21 REPONSES OFFICIELLES (de ton fichier) ====================
REPONSES = {
    "CONTACT_COMPLET": """Bonjour Monsieur,

La Légion recrute des gens de toutes nationalités et de toutes professions.
Pour postuler, il faut être âgé de plus de 17 ans et de moins de 40 ans le jour de la présentation au poste d'information,
il suffit de vous rendre en France Métropolitaine dans un poste de recrutement de votre région,
ou directement à Aubagne (Quartier Viénot, 13784 Aubagne) ou au Fort de Nogent (Boulevard du 25 août 1944, 94125 Fontenay-Sous-Bois).

Le recrutement de la Légion Étrangère est ouvert en permanence, nos postes sont ouverts 7j/7 et 24h/24.
Pour des raisons pratiques, évitez de vous présenter après 21h, si possible.
Comme document principal, vous devez présenter votre passeport (valide pour les pays hors SCHENGEN).
Étant donné que le processus de sélection prend environ 3 semaines, nous recommandons aux non-Schengen d'obtenir au moins un visa d'un mois,
pour éviter de se retrouver dans une situation illégale dans le cas où ils ne seraient pas sélectionnés. Visa touristique étant la plus facile à obtenir.
Aucun recrutement n'est effectué dans un pays étranger ou en ligne.
Toutes les informations et conditions peuvent être trouvées sur notre site web :

https://www.legion-recrute.com/fr/centres-de-recrutement

Cordialement
Service de recrutement""",

    "CONTACT_COURT": """Bonjour,

Vous trouverez toutes les informations nécessaires concernant le processus de recrutement en cliquant sur le lien ci-dessous :

https://www.legion-recrute.com/fr/centres-de-recrutement

Cordialement
Service de recrutement""",

    "DOCUMENTS": """Bonjour,

Pour les candidats de l'Union Européenne possédant la nationalité d'un des pays de l'espace SCHENGEN,
être porteur d'une carte nationale d'identité ou d'un passeport, en cours de validité OU PAS.
Pour les candidats ne faisant pas partie de l'espace SCHENGEN, il faut obligatoirement être en possession d'un passeport en cours de validité.
Pas de photocopies, cartes de séjour ou titres de voyage.

Cordialement
Service de recrutement""",

    "VISA_PERIME": """Bonjour,

Si vous êtes sélectionné(e), vous signerez votre premier contrat de cinq ans et commencerez votre service militaire dans la Légion Étrangère française. Après avoir servi ce contrat, vous obtiendrez votre titre de séjour et deviendrez éligible à la nationalité française.

https://www.legion-recrute.com/fr/devenir-legionnaire/la-selection

Cordialement
Service de recrutement""",

    "SANS_MOYENS": """Monsieur,

La Légion recrute en flux continu tout au long de l'année. Pas d'inscriptions ni rendez-vous, pas d'invitations ni aide aux déplacements.
Il n'y a pas de bureaux de recrutement en dehors de la France, ni d'agents de liaison auprès des ambassades, c'est à vous de trouver un moyen de vous rendre en France pour pouvoir s'engager.
Lorsque vous êtes décidé à nous rejoindre, présentez-vous dans un de nos centres de recrutement. Nos postes sont ouverts 7j/7 et 24h/24.
https://www.legion-recrute.com/fr/centres-de-recrutement

Cordialement
Service de recrutement""",

    "ETAT_PHYSIQUE": """Bonjour Monsieur,

Malheureusement, votre état de santé ne répond pas aux critères requis pour le service militaire.
Aucun traitement, maladie chronique ni handicap physique ou mental ne sera toléré dans le centre de sélection.
Nous vous encourageons à explorer d'autres possibilités que la Légion Étrangère française.

Cordialement
Service de recrutement""",

    "NON_NAGEUR": """Il est conseillé de savoir nager 25 mètres sans assistance matérielle. Cependant vous pouvez vous présenter à la sélection même si vous ne savez pas nager. Vous apprendrez à l'école de la Légion Etrangère.""",

    "NOURRITURE": """Bonjour Monsieur,

S'engager dans la Légion Étrangère française c'est rejoindre une armée professionnelle avec une hiérarchie militaire stricte.
Cela signifie que vous devrez faire ce qu'on vous ordonne, aller là où on vous le dit et manger ce qu'on vous donne, comme tous les autres légionnaires.
Si ces faits sont acceptables pour vous, vous pouvez vous présenter à l'un de nos centres de recrutement avec votre passeport,
sinon, nous vous encourageons à envisager d'autres options que l'engagement à la Légion Étrangère française.

Cordialement
Service de recrutement""",

    "LIMITE_AGE": """Bonjour Monsieur,

Malheureusement, l'âge limite pour l'engagement est 40 ans.
Nous vous encourageons à explorer d'autres possibilités que la Légion Étrangère française.

Cordialement
Service de recrutement""",

    "FEMMES": """Chère Madame,

La Légion étrangère française est, par tradition, une unité composée exclusivement de combattants masculins et ne recrute donc pas de candidates.
Une fois que vous aurez obtenu la nationalité française, vous pourrez postuler pour intégrer les forces armées régulières françaises.

Cordialement
Service de recrutement""",

    "FAMILLE": """Monsieur,

La Légion étrangère française recrute, par tradition, exclusivement des combattants masculins célibataires.
Vous ne pouvez pas avoir de famille pendant la durée de votre premier contrat de cinq ans.
Le nom de la femme ou des enfants dans votre passeport entraînera un refus automatique au centre de sélection.

Cordialement
Service de recrutement""",

    "RUS_UKR": """Bonjour Monsieur,

Actuellement, la Légion Étrangère française ne recrute pas des ressortissants Russes et Ukrainiens
ni les combattants ayant participer au conflit entre les deux pays jusqu'à sa résolution définitive.

Cordialement
Service de recrutement""",

    "CHINOIS": """Bonjour,

Actuellement, pour des raisons diplomatiques, la Légion Étrangère française ne recrute plus des ressortissants chinois jusqu'à nouvel ordre.

Cordialement
Service de recrutement""",

    "HARYANA": """Bonjour Monsieur,

Actuellement, pour des raisons diplomatiques, la Légion Étrangère française ne recrute plus des ressortissants Indiens de l'état de Haryana jusqu'à nouvel ordre.

Cordialement
Service de recrutement""",

    "CRIMES_DELITS": """Bonjour,

Nous n'engageons pas les candidats faisant l'objet de procédures judiciaires en cours (inaptitudes temporaires jusqu'à prononcer du jugement).
En revanche, les candidats ayant déjà été jugés peuvent se présenter ; leur candidature sera étudiée au cas par cas, en fonction de la nature de la peine prononcée (sursis simple, sursis probatoire, bracelet électronique, ...). 

Cordialement
Service de recrutement""",

    "DEUXIEME_ESSAI": """Bonjour,

Après n'avoir pas été sélectionnés au Centre de sélection à Aubagne, les candidats reçoivent leur "Fiche de décharge" avant de quitter la caserne.
Sur cette fiche sont précisés les 3 options pour pouvoir se représenter encore une fois à la sélection :

- SANS DÉLAI = le candidat peut se représenter quand il veut ;
- AJOURNÉ DE 3 à 12 MOIS = le candidat peut se représenter après une remise à niveau de 3 à 12 mois ;
- INAPTE DÉFINITIF = le candidat ne peut plus se représenter.

Dans votre cas, vous pouvez vous représenter (ou pas) selon l'option sur votre "Fiche de décharge".
Les informations sur le personnel de la Légion Étrangère, anciens ou actifs, sont confidentielles.
Sans votre "Fiche de décharge", le Service de recrutement ne peut pas vous aider.
https://www.legion-recrute.com/fr/centres-de-recrutement

Cordialement
Service de recrutement""",

    "INAPTE_DEFINITIF": """Monsieur,

Quand vous avez été définitivement refusé au cours du processus de sélection (INAPTE DÉFINITIF), cela signifie que le commandement de la Légion étrangère
a estimé que, malgré les qualités du candidat, celui-ci ne possédait pas les aptitudes nécessaires pour devenir légionnaire.
Cette décision est définitive et le candidat est donc exclu du processus de sélection. Il est donc inutile de déposer une nouvelle candidature ou de demander des documents concernant ce rejet.

Étant donné que le médecin militaire n'a pas précisé le motif de votre inéligibilité définitive, cette décision n'est certainement pas liée à un problème de santé.
Nous vous invitons à envisager d'autres options que l'engagement à la Légion Étrangère française.

Cordialement
Service de recrutement""",

    "DERNIERE_OPTION": """Bonjour Monsieur,

Quand vous avez été définitivement refusé au cours du processus de sélection (INAPTE DÉFINITIF), cela signifie que le commandement de la Légion étrangère a estimé que,
malgré les qualités du candidat, celui-ci ne possédait pas les aptitudes nécessaires pour devenir légionnaire.
Cette décision est définitive, et le candidat est donc exclu du processus de sélection. Il est donc inutile de présenter une nouvelle candidature ou de demander par écrit une nouvelle chance de postuler.

Dernière option : vous pouvez envoyer une lettre manuscrite au général commandant la Légion Étrangère française, dans laquelle vous expliquerez les raisons qui vous poussent à postuler à nouveau.
Lui seul a le pouvoir d'approuver votre retour dans le processus de sélection :

COMMANDEMENT DE LA LÉGION ÉTRANGÈRE
DRHLE
Quartier Viénot - B.P. 21 355
13 784 AUBAGNE CEDEX
France

(Lettre recommandée manuscrite uniquement)

Cordialement,
Service de recrutement""",

    "RENGAGEMENT": """Bonjour,

Votre seule possibilité de rejoindre nos rangs est d'envoyer une lettre manuscrite au général Commandant la Légion Étrangère,
(avec en pièce jointe votre "Certificat de Bon Conduite")
dans laquelle vous expliquerez les raisons qui vous poussent à revenir dans l'institution.
Lui seul a le pouvoir d'accorder votre demande de retour :

COMMANDEMENT DE LA LÉGION ÉTRANGÈRE
DRHLE
Quartier Viénot - B.P. 21 355
13 784 AUBAGNE CEDEX
France

(Lettre recommandée manuscrite uniquement)

Cordialement
Service de recrutement""",

    "CERTIFICAT_BONNE_CONDUITE": """Monsieur,

Le "Certificat de Bonne Conduite" est un document UNIQUE que les légionnaires reçoivent lorsqu'ils quittent l'institution après un service honorable.
Il sert de preuve d'une bonne attitude qui doit être jointe à votre CV lors de la recherche d'un nouvel emploi.
Si vous n'avez pas reçu ce document au moment de votre départ, cela signifie que le commandement de la Légion Étrangère a estimé que, malgré ses qualités, le légionnaire en partance ne mérite pas de l'avoir.
Ce fait réduit considérablement vos possibilités et ne permet pas de retrouver votre ancien rang lors d'un éventuel rengagement.

Cordialement
Service de recrutement""",

    "PARENTS_INQUIETS": """Bonjour,

Les informations sur le personnel de la Légion Étrangère sont confidentielles.
Si la personne que vous recherchez a déjà rejoint nos rangs, il pourra entrer en contact
avec sa famille dans quelques mois, après sa formation initiale.

https://www.legion-recrute.com/fr/devenir-legionnaire/la-selection

Cordialement
Service de recrutement"""
}

# ==================== CATEGORISATION (ordre de réflexion de ton fichier) ====================
def classifier_message(texte):
    t = texte.lower()
    
    # 1. FAMILLE / TIERS ? (ce n'est pas le candidat)
    if any(k in t for k in ["mon fils", "mon frère", "ma famille", "cherche", "aucune nouvelle", "inquiet", "mon mari", "mon enfant"]):
        return "PARENTS_INQUIETS", "CAT_5"
    
    # 2. DEJA PASSE PAR SELECTION ?
    if any(k in t for k in ["refusé", "refuse", "inapte définitif", "inapte definitif", "2e essai", "deuxième essai", "dernière chance", "faire appel", "ancien légionnaire", "rengager", "revenir", "j'ai servi", "certificat de bonne conduite", "fiche de décharge", "ajourné"]):
        if "inapte définitif" in t or "inapte definitif" in t:
            if "dernière" in t or "chance" in t or "lettre" in t:
                return "DERNIERE_OPTION", "CAT_4"
            return "INAPTE_DEFINITIF", "CAT_4"
        if "2e essai" in t or "deuxieme" in t or "me représenter" in t or "encore une fois" in t or "fich" in t:
            return "DEUXIEME_ESSAI", "CAT_4"
        if "rengag" in t or "ancien légionnaire" in t or "j'ai servi" in t:
            return "RENGAGEMENT", "CAT_4"
        if "certificat" in t and "conduite" in t:
            return "CERTIFICAT_BONNE_CONDUITE", "CAT_4"
        return "DEUXIEME_ESSAI", "CAT_4"
    
    # 3. SITUATION JUDICIAIRE ?
    if any(k in t for k in ["prison", "casier", "jugé", "juge", "tribunal", "crime", "délit", "delit", "bracelet", "procès", "procès", "condamné"]):
        return "CRIMES_DELITS", "CAT_3"
    
    # 4. CRITERES D'EXCLUSION ?
    # Age
    import re
    age_match = re.search(r"(\d{2})\s*ans", t)
    if age_match:
        try:
            age = int(age_match.group(1))
            if age >= 40:
                return "LIMITE_AGE", "CAT_2"
        except: pass
    if any(k in t for k in ["41 ans", "42 ans", "43 ans", "45 ans", "trop âgé", "trop age", "40 ans"]):
        return "LIMITE_AGE", "CAT_2"
    if any(k in t for k in ["femme", "fille", "madame candidate", "je suis une femme"]):
        return "FEMMES", "CAT_2"
    if any(k in t for k in ["marié", "marie", "épouse", "epouse", "enfant", "bébé", "famille"]):
        return "FAMILLE", "CAT_2"
    if any(k in t for k in ["russe", "russie", "ukrainien", "ukraine"]):
        return "RUS_UKR", "CAT_2"
    if "chinois" in t or "chine" == t.strip():
        return "CHINOIS", "CAT_2"
    if "haryana" in t or ("indien" in t and "haryana" in t):
        return "HARYANA", "CAT_2"
    
    # 5. PREMIER CONTACT - sous-catégories
    if any(k in t for k in ["document", "papier", "passeport", "carte d'identité", "qu'est-ce qu'il faut"]):
        return "DOCUMENTS", "CAT_1"
    if any(k in t for k in ["visa", "périmé", "sans papier", "séjour", "illégal", "touristique"]):
        return "VISA_PERIME", "CAT_1"
    if any(k in t for k in ["pas d'argent", "billet d'avion", "aide", "qui paye", "ambassade", "bureau dans mon pays", "sans moyens", "pas de moyens"]):
        return "SANS_MOYENS", "CAT_1"
    if any(k in t for k in ["malade", "diabète", "asthme", "blessure", "handicap", "opération", "traitement", "vue", "dent", "santé", "physique"]):
        return "ETAT_PHYSIQUE", "CAT_1"
    if "nager" in t or "natation" in t or "nage" in t:
        return "NON_NAGEUR", "CAT_1"
    if any(k in t for k in ["halal", "végétarien", "porc", "manger", "nourriture", "régime", "mange pas"]):
        return "NOURRITURE", "CAT_1"
    
    # Par défaut premier contact
    if len(t.split()) <= 5:
        return "CONTACT_COURT", "CAT_1"
    return "CONTACT_COMPLET", "CAT_1"

# ==================== TRADUCTION ====================
def traduire(texte, target='fr'):
    if not TRANSLATION_ENABLED:
        return texte
    try:
        return GoogleTranslator(source='auto', target=target).translate(texte)
    except:
        return texte

def detecter_langue_simple(texte):
    mots_fr = ["bonjour","salut","comment","combien","prix","formation","inscription","merci","âge","document","visa"]
    if any(m in texte.lower() for m in mots_fr):
        return 'fr'
    return 'en'

# ==================== WHATSAPP ====================
def send_whatsapp(to, payload):
    url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"}
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=10)
        print(f"-> {to}: {r.status_code}")
        return r
    except Exception as e:
        print(f"Erreur: {e}")
        return None

def send_text(to, text):
    payload = {"messaging_product": "whatsapp","to": to,"type": "text","text": {"body": text}}
    return send_whatsapp(to, payload)

def send_main_menu(to, lang='fr'):
    body_text = "Salama ! Bienvenue au Recrutement Légion Étrangère 👋\nChoisissez votre catégorie:" if lang=='fr' else traduire("Bienvenue Légion Étrangère - Choisissez catégorie:", target=lang)
    payload = {
        "messaging_product": "whatsapp","to": to,"type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body_text},
            "footer": {"text": "Service Recrutement"},
            "action": {
                "button": "Voir les catégories",
                "sections": [{
                    "title": "Catégories",
                    "rows": [
                        {"id": "CAT_1", "title": "1. Premier contact", "description": "Infos générales recrutement"},
                        {"id": "CAT_2", "title": "2. Critères exclusion", "description": "Age, femmes, famille..."},
                        {"id": "CAT_3", "title": "3. Situation judiciaire", "description": "Casier, prison..."},
                        {"id": "CAT_4", "title": "4. Déjà passé sélection", "description": "Refus, rengagement..."},
                        {"id": "CAT_5", "title": "5. Famille / Tiers", "description": "Parents inquiets"},
                    ]
                }]
            }
        }
    }
    send_whatsapp(to, payload)

def send_submenu(to, cat_id, lang='fr'):
    menus = {
        "CAT_1": [
            {"id": "SUB_1_1", "title": "Comment postuler", "desc": "Infos complètes"},
            {"id": "SUB_1_2", "title": "Contact court", "desc": "Lien rapide"},
            {"id": "SUB_1_3", "title": "Documents", "desc": "Passeport, CIN"},
            {"id": "SUB_1_4", "title": "Visa", "desc": "Visa périmé"},
            {"id": "SUB_1_5", "title": "Sans moyens", "desc": "Pas d'argent, billet"},
            {"id": "SUB_1_6", "title": "Etat physique", "desc": "Santé, maladie"},
            {"id": "SUB_1_7", "title": "Nage", "desc": "Je ne sais pas nager"},
            {"id": "SUB_1_8", "title": "Nourriture", "desc": "Halal, végétarien"},
        ],
        "CAT_2": [
            {"id": "SUB_2_1", "title": "Limite âge 40+", "desc": "Trop âgé"},
            {"id": "SUB_2_2", "title": "Femmes", "desc": "Candidate femme"},
            {"id": "SUB_2_3", "title": "Marié / Famille", "desc": "Avec enfants"},
            {"id": "SUB_2_4", "title": "Russe/Ukrainien", "desc": "Nationalité RUS/UKR"},
            {"id": "SUB_2_5", "title": "Chinois", "desc": "Nationalité chinoise"},
            {"id": "SUB_2_6", "title": "Haryana Inde", "desc": "Etat Haryana"},
        ],
        "CAT_3": [
            {"id": "SUB_3_1", "title": "Casier judiciaire", "desc": "Prison, procès"},
        ],
        "CAT_4": [
            {"id": "SUB_4_1", "title": "2e essai", "desc": "Refusé, fiche décharge"},
            {"id": "SUB_4_2", "title": "Inapte définitif", "desc": "Refus définitif"},
            {"id": "SUB_4_3", "title": "Dernière option", "desc": "Lettre au Général"},
            {"id": "SUB_4_4", "title": "Rengagement", "desc": "Ancien légionnaire"},
            {"id": "SUB_4_5", "title": "Certificat conduite", "desc": "Bonne conduite"},
        ],
        "CAT_5": [
            {"id": "SUB_5_1", "title": "Parents inquiets", "desc": "Recherche légionnaire"},
        ]
    }
    rows = menus.get(cat_id, [])
    if not rows:
        send_text(to, "Catégorie non trouvée")
        return
    payload = {
        "messaging_product": "whatsapp","to": to,"type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": f"Choisissez une sous-catégorie de {cat_id}:"},
            "footer": {"text": "Légion Étrangère"},
            "action": {"button": "Sous-catégories", "sections": [{"title": cat_id, "rows": [{"id": r["id"], "title": r["title"], "description": r["desc"]} for r in rows]}]}
        }
    }
    send_whatsapp(to, payload)

def get_response_for_sub(sub_id):
    mapping = {
        "SUB_1_1": "CONTACT_COMPLET", "SUB_1_2": "CONTACT_COURT", "SUB_1_3": "DOCUMENTS",
        "SUB_1_4": "VISA_PERIME", "SUB_1_5": "SANS_MOYENS", "SUB_1_6": "ETAT_PHYSIQUE",
        "SUB_1_7": "NON_NAGEUR", "SUB_1_8": "NOURRITURE",
        "SUB_2_1": "LIMITE_AGE", "SUB_2_2": "FEMMES", "SUB_2_3": "FAMILLE",
        "SUB_2_4": "RUS_UKR", "SUB_2_5": "CHINOIS", "SUB_2_6": "HARYANA",
        "SUB_3_1": "CRIMES_DELITS",
        "SUB_4_1": "DEUXIEME_ESSAI", "SUB_4_2": "INAPTE_DEFINITIF", "SUB_4_3": "DERNIERE_OPTION",
        "SUB_4_4": "RENGAGEMENT", "SUB_4_5": "CERTIFICAT_BONNE_CONDUITE",
        "SUB_5_1": "PARENTS_INQUIETS"
    }
    key = mapping.get(sub_id)
    return REPONSES.get(key, "Réponse non trouvée. Tapez MENU.")

def send_alerte_moderateur(original, traduit_fr, from_number, cat, sub_key):
    for admin in ADMIN_NUMBERS:
        with lock:
            pending_translations[admin] = {"original": original, "from": from_number}
    for admin in ADMIN_NUMBERS:
        payload = {
            "messaging_product": "whatsapp","to": admin,"type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": f"👁️ Supervision\n👤 +{from_number}\n📂 {cat} -> {sub_key}\n📝 Original: {original}\n🇫🇷 FR: {traduit_fr}\n✅ Bot a répondu auto."},
                "footer": {"text": "Vérification modo"},
                "action": {"buttons": [
                    {"type": "reply","reply": {"id": "TRANSLATE_FR","title": "🇫🇷 Traduire"}},
                    {"type": "reply","reply": {"id": "STATS","title": "📊 Stats"}},
                ]}
            }
        }
        send_whatsapp(admin, payload)

def log_message(from_number, message, cat, sub_key):
    with lock:
        message_logs.append({"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "from": from_number, "message": message, "cat": cat, "sub": sub_key})
        if len(message_logs) > 1000:
            message_logs.pop(0)
        save_logs()

# ==================== COMMANDES MODO ====================
def handle_modo(from_number, body):
    bl = body.lower().strip()
    if bl in ["bot off","off","/off"]:
        global BOT_ENABLED
        BOT_ENABLED = False
        send_text(from_number, "🔴 Bot désactivé")
        return True
    if bl in ["bot on","on","/on"]:
        BOT_ENABLED = True
        send_text(from_number, "🟢 Bot activé")
        return True
    if body == "TRANSLATE_FR":
        with lock:
            data = pending_translations.get(from_number)
        if data:
            send_text(from_number, f"📝 {data['original']}\n🇫🇷 {traduire(data['original'], 'fr')}")
        return True
    if bl in ["stats","numeros","list"]:
        with lock:
            total = len(message_logs)
            derniers = message_logs[-10:]
        txt = f"📊 Stats - Total: {total}\nBot: {'ACTIF' if BOT_ENABLED else 'OFF'}\n\n10 derniers:\n"
        for l in derniers[::-1]:
            txt += f"+{l['from']} - {l['cat']}/{l['sub']}\n"
        send_text(from_number, txt)
        return True
    if body == "STATS":
        return handle_modo(from_number, "stats")
    return False

# ==================== WEBHOOKS ====================
@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge")
    return "Erreur", 403

@app.route("/webhook", methods=["POST"])
def incoming():
    data = request.get_json()
    try:
        value = data["entry"][0]["changes"][0]["value"]
        if "messages" not in value:
            return "OK", 200
        msg = value["messages"][0]
        from_number = msg["from"]
        from_clean = from_number.replace("+","").replace(" ","")

        if from_clean in blocked_numbers:
            return "OK", 200

        if msg.get("type") == "interactive":
            inter = msg.get("interactive", {})
            body = inter.get("button_reply", {}).get("id") or inter.get("list_reply", {}).get("id", "")
            is_button = True
        else:
            body = msg.get("text", {}).get("body", "").strip()
            is_button = False

        is_admin = from_clean in ADMIN_NUMBERS or "261332603059" in from_clean
        if is_admin and handle_modo(from_number, body):
            return "OK", 200

        if not BOT_ENABLED:
            if not is_button and body:
                log_message(from_number, body, "BOT_OFF", "MANUEL")
                for admin in ADMIN_NUMBERS:
                    send_text(admin, f"📩 BOT OFF - +{from_number}: {body}")
            return "OK", 200

        # BOT ACTIF - AUTO REPONSE MULTI-CLIENTS
        if is_button:
            if body.startswith("CAT_"):
                send_submenu(from_number, body)
            elif body.startswith("SUB_"):
                resp = get_response_for_sub(body)
                # Traduire si besoin
                lang = detecter_langue_simple(resp)
                # On envoie la réponse officielle
                send_text(from_number, resp + "\n\nTapez MENU pour revenir au menu principal.")
                log_message(from_number, f"CLIC {body}", body.split("_")[1] if "_" in body else "?", body)
            return "OK", 200
        else:
            if not body:
                return "OK", 200
            # Classification automatique selon ton fichier de catégorisation
            sub_key, cat = classifier_message(body)
            resp_text = REPONSES.get(sub_key, REPONSES["CONTACT_COMPLET"])
            
            # Détecte langue pour répondre dans la bonne langue
            lang_client = detecter_langue_simple(body)
            if lang_client != 'fr' and TRANSLATION_ENABLED:
                try:
                    resp_envoi = traduire(resp_text, target=lang_client)
                except:
                    resp_envoi = resp_text
            else:
                resp_envoi = resp_text
            
            # Répond auto instantanément (multi-clients)
            send_text(from_number, resp_envoi)
            # Propose menu si besoin d'autre chose
            # send_main_menu(from_number, lang_client)  # Optionnel, décommenter si tu veux renvoyer menu après chaque réponse
            
            # Log + alerte modo supervision
            log_message(from_number, body, cat, sub_key)
            send_alerte_moderateur(body, REPONSES.get(sub_key, "")[:200], from_number, cat, sub_key)
            return "OK", 200

    except Exception as e:
        print(f"Erreur: {e}")
        import traceback
        traceback.print_exc()
    return "OK", 200

@app.route("/", methods=["GET"])
def home():
    with lock:
        total = len(message_logs)
    return f"Bot Légion Étrangère - 5 Catégories / 21 Réponses - {'ACTIF' if BOT_ENABLED else 'OFF'} - Messages: {total}"

@app.route("/logs", methods=["GET"])
def view_logs():
    with lock:
        logs = message_logs[-100:][::-1]
    html = "<h1>Logs Légion Étrangère - 100 derniers</h1><table border=1><tr><th>Heure</th><th>Numéro</th><th>Catégorie</th><th>Sous-cat</th><th>Message</th></tr>"
    for l in logs:
        html += f"<tr><td>{l['time']}</td><td>+{l['from']}</td><td>{l['cat']}</td><td>{l['sub']}</td><td>{l['message'][:100]}</td></tr>"
    html += "</table>"
    return html

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
