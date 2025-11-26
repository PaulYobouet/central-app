import logging
import random
import requests
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

from django import forms
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, get_object_or_404
from django.views.decorators.csrf import csrf_exempt

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Application, UserApplication, Profile, ConnectionLog
from .serializers import ApplicationSerializer
from .utils.jwt_utils import make_jwt_for_user, verify_jwt

logger = logging.getLogger(__name__)

BIBLE_VERSES = [
    # Ancien Testament
    ("Au commencement, Dieu créa les cieux et la terre.", "Genèse 1:1"),
    ("L'Éternel est mon berger: je ne manquerai de rien.", "Psaume 23:1"),
    ("Car je connais les projets que j'ai formés sur vous, dit l'Éternel, projets de paix et non de malheur, afin de vous donner un avenir et de l'espérance.", "Jérémie 29:11"),
    ("Cherchez l'Éternel pendant qu'il se trouve; invoquez-le, tandis qu'il est près.", "Ésaïe 55:6"),
    ("Ne crains rien, car je suis avec toi; ne promène pas des regards inquiets, car je suis ton Dieu; je te fortifie, je viens à ton secours, je te soutiens de ma droite triomphante.", "Ésaïe 41:10"),
    ("Confie-toi en l'Éternel de tout ton cœur, et ne t'appuie pas sur ta sagesse; reconnais-le dans toutes tes voies, et il aplanira tes sentiers.", "Proverbes 3:5-6"),
    ("Ta parole est une lampe à mes pieds, et une lumière sur mon sentier.", "Psaume 119:105"),
    ("L'Éternel est ma lumière et mon salut: de qui aurais-je crainte? L'Éternel est le soutien de ma vie: qui pourrais-je redouter?", "Psaume 27:1"),
    ("Remets ton sort à l'Éternel, et il te soutiendra, il ne laissera jamais chanceler le juste.", "Psaume 37:5"),
    ("Car mes pensées ne sont pas vos pensées, et vos voies ne sont pas mes voies, dit l'Éternel.", "Ésaïe 55:8"),
    ("L'homme ne vivra pas de pain seulement, mais de toute parole qui sort de la bouche de Dieu.", "Deutéronome 8:3"),
    ("L'amour est patient, il est plein de bonté; l'amour n'est point envieux; l'amour ne se vante point, il ne s'enfle point d'orgueil.", "1 Corinthiens 13:4"),
    ("Éternel, tu me sondes et tu me connais, tu sais quand je m'assieds et quand je me lève.", "Psaume 139:1-2"),
    ("Quand je contemple les cieux, ouvrage de tes mains, la lune et les étoiles que tu as créées.", "Psaume 8:3"),
    ("L'Éternel est proche de ceux qui ont le cœur brisé, et il sauve ceux qui ont l'esprit dans l'abattement.", "Psaume 34:18"),
    ("Car nul n'est abandonné de l'Éternel, et nul n'est dans la misère en espérant en lui.", "Psaume 34:22"),
    ("C'est de l'Éternel que viennent le secours et la bénédiction; ton peuple est béni de toi.", "Psaume 3:8"),
    ("Heureux l'homme qui ne marche pas selon le conseil des méchants, qui ne s'arrête pas sur la voie des pécheurs, et qui ne s'assied pas en compagnie des moqueurs.", "Psaume 1:1"),
    ("L'Éternel est ma force et mon bouclier; en lui mon cœur a confiance, et je suis secouru.", "Psaume 28:7"),
    ("Dieu est pour nous un refuge et un appui, un secours qui ne manque jamais dans la détresse.", "Psaume 46:1"),

    # Nouveau Testament
    ("Car Dieu a tant aimé le monde qu'il a donné son Fils unique, afin que quiconque croit en lui ne périsse point, mais qu'il ait la vie éternelle.", "Jean 3:16"),
    ("Je puis tout par celui qui me fortifie.", "Philippiens 4:13"),
    ("La paix que je vous laisse, je vous la donne; je ne vous la donne pas comme le monde la donne. Que votre cœur ne se trouble point, et ne s'alarme point.", "Jean 14:27"),
    ("Nous savons, du reste, que toutes choses concourent au bien de ceux qui aiment Dieu, de ceux qui sont appelés selon son dessein.", "Romains 8:28"),
    ("Si nous confessons nos péchés, il est fidèle et juste pour nous les pardonner, et pour nous purifier de toute iniquité.", "1 Jean 1:9"),
    ("Car c'est par la grâce que vous êtes sauvés, par le moyen de la foi. Et cela ne vient pas de vous, c'est le don de Dieu.", "Éphésiens 2:8"),
    ("Jésus lui dit: Je suis le chemin, la vérité, et la vie. Nul ne vient au Père que par moi.", "Jean 14:6"),
    ("Voici, je me tiens à la porte, et je frappe. Si quelqu'un entend ma voix et ouvre la porte, j'entrerai chez lui, je souperai avec lui, et lui avec moi.", "Apocalypse 3:20"),
    ("Mais cherchez premièrement le royaume et la justice de Dieu; et toutes ces choses vous seront données par-dessus.", "Matthieu 6:33"),
    ("Venez à moi, vous tous qui êtes fatigués et chargés, et je vous donnerai du repos.", "Matthieu 11:28"),
    ("Car là où deux ou trois sont assemblés en mon nom, je suis au milieu d'eux.", "Matthieu 18:20"),
    ("Je vous laisse la paix, je vous donne ma paix. Je ne vous donne pas comme le monde donne.", "Jean 14:27"),
    ("Il n'y a donc maintenant aucune condamnation pour ceux qui sont en Jésus-Christ.", "Romains 8:1"),
    ("Qui nous séparera de l'amour de Christ? Sera-ce la tribulation, ou l'angoisse, ou la persécution, ou la faim, ou la nudité, ou le péril, ou l'épée?", "Romains 8:35"),
    ("Soumettez-vous donc à Dieu; résistez au diable, et il fuira loin de vous.", "Jacques 4:7"),
    ("Humiliez-vous donc sous la puissante main de Dieu, afin qu'il vous élève au temps convenable.", "1 Pierre 5:6"),
    ("Rejetez loin de vous toutes les transgressions par lesquelles vous avez péché; faitez-vous un cœur nouveau et un esprit nouveau.", "Ézéchiel 18:31"),
    ("Mais le fruit de l'Esprit, c'est l'amour, la joie, la paix, la patience, la bonté, la bénignité, la fidélité, la douceur, la tempérance.", "Galates 5:22-23"),
    ("Revêtez-vous de toutes les armes de Dieu, afin de pouvoir tenir ferme contre les ruses du diable.", "Éphésiens 6:11"),
    ("Car ce n'est pas un esprit de timidité que Dieu nous a donné, mais un esprit de force, d'amour et de sagesse.", "2 Timothée 1:7"),
    ("Et la parole a été faite chair, et elle a habité parmi nous, pleine de grâce et de vérité; et nous avons contemplé sa gloire, une gloire comme la gloire du Fils unique venu du Père.", "Jean 1:14"),
    ("Car l'Éternel donne la sagesse; de sa bouche sortent la connaissance et l'intelligence.", "Proverbes 2:6"),
    ("Heureux ceux qui ont faim et soif de la justice, car ils seront rassasiés.", "Matthieu 5:6"),
    ("Ayez en vous les sentiments qui étaient en Jésus-Christ.", "Philippiens 2:5"),
    ("Soyez toujours joyeux. Priez sans cesse. Rendez grâces en toutes choses, car c'est à votre égard la volonté de Dieu en Jésus-Christ.", "1 Thessaloniciens 5:16-18"),
    ("Ne vous inquiétez de rien; mais en toute chose faites connaître vos besoins à Dieu par des prières et des supplications, avec des actions de grâces.", "Philippiens 4:6"),
    ("Et la paix de Dieu, qui surpasse toute intelligence, gardera vos cœurs et vos pensées en Jésus-Christ.", "Philippiens 4:7"),
    ("Je suis le cep, vous êtes les sarments. Celui qui demeure en moi et en qui je demeure porte beaucoup de fruit, car sans moi vous ne pouvez rien faire.", "Jean 15:5"),
    ("Mais vous recevrez une puissance, le Saint-Esprit survenant sur vous, et vous serez mes témoins à Jérusalem, dans toute la Judée, dans la Samarie, et jusqu'aux extrémités de la terre.", "Actes 1:8"),
    ("Car je n'ai point honte de l'Évangile: c'est une puissance de Dieu pour le salut de quiconque croit.", "Romains 1:16"),
    ("Et nous, nous avons connu l'amour que Dieu a pour nous, et nous y avons cru. Dieu est amour; et celui qui demeure dans l'amour demeure en Dieu, et Dieu demeure en lui.", "1 Jean 4:16"),
    ("Celui qui n'a point connu le péché, il l'a fait devenir péché pour nous, afin que nous devenions en lui justice de Dieu.", "2 Corinthiens 5:21"),
    ("C'est par la foi que vous êtes sauvés, et cela ne vient pas de vous, c'est le don de Dieu.", "Éphésiens 2:8"),
    ("Examinez toutes choses; retenez ce qui est bon.", "1 Thessaloniciens 5:21"),
    ("Car les armes avec lesquelles nous combattons ne sont pas charnelles; mais elles sont puissantes, par la vertu de Dieu, pour renverser des forteresses.", "2 Corinthiens 10:4"),
    ("Mais celui qui met sa confiance en l'Éternel est environné de sa grâce.", "Psaume 32:10"),
    ("L'Éternel est bon, un refuge au jour de la détresse; il connaît ceux qui se confient en lui.", "Nahum 1:7"),
    ("Car je suis persuadé que ni la mort ni la vie, ni les anges ni les dominations, ni les choses présentes ni les choses à venir, ni les puissances, ni la hauteur ni la profondeur, ni aucune autre créature ne pourra nous séparer de l'amour de Dieu manifesté en Jésus-Christ notre Seigneur.", "Romains 8:38-39"),
    ("Heureux les artisans de paix, car ils seront appelés fils de Dieu.", "Matthieu 5:9"),
    ("Que votre lumière luise ainsi devant les hommes, afin qu'ils voient vos bonnes œuvres, et qu'ils glorifient votre Père qui est dans les cieux.", "Matthieu 5:16"),
    ("Si quelqu'un veut venir après moi, qu'il renonce à lui-même, qu'il se charge de sa croix, et qu'il me suive.", "Marc 8:34"),
    ("Car le Fils de l'homme est venu, non pour être servi, mais pour servir et donner sa vie comme la rançon de plusieurs.", "Marc 10:45"),
    ("Je suis la résurrection et la vie. Celui qui croit en moi vivra, quand même il serait mort.", "Jean 11:25"),
    ("Il n'y a de salut en aucun autre; car il n'y a sous le ciel aucun autre nom qui ait été donné parmi les hommes, par lequel nous devions être sauvés.", "Actes 4:12"),
    ("Et nous savons que le Fils de Dieu est venu, et qu'il nous a donné l'intelligence pour connaître le Véritable; et nous sommes dans le Véritable, en son Fils Jésus-Christ.", "1 Jean 5:20"),
    ("Mais crois-tu, ô homme, qui juges ceux qui commettent de telles choses, et qui les fais, que tu échapperas au jugement de Dieu?", "Romains 2:3"),
    ("Car tous ont péché et sont privés de la gloire de Dieu.", "Romains 3:23"),
    ("Car le salaire du péché, c'est la mort; mais le don gratuit de Dieu, c'est la vie éternelle en Jésus-Christ notre Seigneur.", "Romains 6:23"),
    ("Si tu confesses de ta bouche le Seigneur Jésus, et si tu crois dans ton cœur que Dieu l'a ressuscité des morts, tu seras sauvé.", "Romains 10:9"),
    ("C'est pourquoi, quiconque me confessera devant les hommes, je le confesserai aussi devant mon Père qui est dans les cieux.", "Matthieu 10:32"),
    ("Et voici ce témoignage, c'est que Dieu nous a donné la vie éternelle, et que cette vie est dans son Fils.", "1 Jean 5:11"),
    ("Car la parole de Dieu est vivante et efficace, plus tranchante qu'une épée quelconque à deux tranchants.", "Hébreux 4:12"),
    ("Jésus-Christ est le même hier, aujourd'hui, et éternellement.", "Hébreux 13:8"),
    ("Approchons-nous donc avec assurance du trône de la grâce, afin d'obtenir miséricorde et de trouver grâce, pour être secourus dans nos besoins.", "Hébreux 4:16"),
    ("Soyez sobres, veillez. Votre adversaire, le diable, rôde comme un lion rugissant, cherchant qui il dévorera.", "1 Pierre 5:8"),
    ("Mais croissez dans la grâce et dans la connaissance de notre Seigneur et Sauveur Jésus-Christ.", "2 Pierre 3:18"),
    ("Celui qui a le Fils a la vie; celui qui n'a pas le Fils de Dieu n'a pas la vie.", "1 Jean 5:12"),
    ("Bien-aimés, aimons nous les uns les autres; car l'amour est de Dieu, et quiconque aime est né de Dieu et connaît Dieu.", "1 Jean 4:7"),
    ("Il essuiera toute larme de leurs yeux, et la mort ne sera plus, et il n'y aura plus ni deuil, ni cri, ni douleur, car les premières choses ont disparu.", "Apocalypse 21:4"),
    ("Voici, je viens bientôt, et ma rétribution est avec moi, pour rendre à chacun selon ce qu'est son œuvre.", "Apocalypse 22:12"),
    ("Que la grâce du Seigneur Jésus-Christ, l'amour de Dieu, et la communication du Saint-Esprit, soient avec vous tous!", "2 Corinthiens 13:13"),
]


def get_random_verse():
    """Retourne un verset biblique aléatoire"""
    return random.choice(BIBLE_VERSES)


def _append_query_params(url, params):
    """Ajoute des paramètres de requête à une URL"""
    scheme, netloc, path, query, fragment = urlsplit(url)
    existing = dict(parse_qsl(query, keep_blank_values=True))
    existing.update({k: str(v) for k, v in params.items() if v is not None})
    new_query = urlencode(existing)
    return urlunsplit((scheme, netloc, path, new_query, fragment))


class LoginForm(forms.Form):
    username = forms.CharField()
    password = forms.CharField(widget=forms.PasswordInput)


@csrf_exempt
def login_view(request):
    """Vue de connexion avec affichage d'un verset biblique aléatoire"""
    form = LoginForm()
    verse = get_random_verse()
    
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password"]
            )
            if user:
                login(request, user)
                profile, _ = Profile.objects.get_or_create(user=user)
                profile.refresh_token()
                ConnectionLog.objects.create(
                    user=user,
                    action="login",
                    ip=request.META.get("REMOTE_ADDR"),
                )
                return redirect("dashboard")
            else:
                return render(
                    request,
                    "login.html",
                    {"form": form, "error": "Identifiants invalides", "verse": {"text": verse[0], "reference": verse[1]}},
                )
    
    return render(request, "login.html", {"form": form, "verse": {"text": verse[0], "reference": verse[1]}})


@login_required
def dashboard(request):
    """Tableau de bord principal avec verset biblique"""
    apps = Application.objects.filter(userapplication__user=request.user)
    verse_text, verse_ref = get_random_verse()
    
    return render(
        request,
        "dashboard.html",
        {
            "apps": apps,
            "verse": {"text": verse_text, "reference": verse_ref},
        },
    )


@login_required
def launch_app(request, app_id):
    """Lancement d'une application avec authentification"""
    app = get_object_or_404(Application, id=app_id)
    allowed = UserApplication.objects.filter(user=request.user, application=app).exists()

    if not allowed:
        allowed_groups = app.allowed_groups.all()
        if allowed_groups.exists():
            user_group_ids = set(request.user.groups.values_list("id", flat=True))
            app_group_ids = set(allowed_groups.values_list("id", flat=True))
            if not (user_group_ids & app_group_ids):
                return render(
                    request,
                    "error.html",
                    {"message": "Accès refusé : vous n'avez pas les droits nécessaires."},
                    status=403,
                )

    jwt_token = make_jwt_for_user(request.user)
    profile, _ = Profile.objects.get_or_create(user=request.user)

    ConnectionLog.objects.create(
        user=request.user,
        application=app,
        action="launch_app",
        ip=request.META.get("REMOTE_ADDR"),
    )
    
    final_url = _append_query_params(
        app.url,
        {
            "jwt": jwt_token,
            "token": profile.token,
            "user_id": request.user.id,
        },
    )
    
    logger.warning(
        "[AUTH HUB] Envoi des jetons pour %s → user_id=%s, profile_token=%s",
        app.name,
        request.user.id,
        profile.token,
    )
    return redirect(final_url)


@login_required
def logout_view(request):
    """Vue de déconnexion avec notification aux applications"""
    user = request.user
    apps = Application.objects.filter(userapplication__user=user).distinct()

    for app in apps:
        if app.logout_url:
            try:
                jwt_token = make_jwt_for_user(user)
                requests.post(app.logout_url, json={"jwt": jwt_token}, timeout=2)
            except Exception:
                pass

    ConnectionLog.objects.create(
        user=user,
        action="logout",
        ip=request.META.get("REMOTE_ADDR"),
    )
    logout(request)
    return redirect("login")


@api_view(["POST"])
def validate_token(request):
    """API de validation de token"""
    token = request.data.get("token")
    if not token:
        return Response({"detail": "token is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        profile = Profile.objects.get(token=token)
    except Profile.DoesNotExist:
        return Response({"valid": False, "reason": "not_found"}, status=status.HTTP_404_NOT_FOUND)

    if not profile.token_is_valid(token):
        return Response({"valid": False, "reason": "expired"}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "valid": True,
            "user_id": profile.user.id,
            "username": profile.user.username,
        }
    )


@api_view(["POST"])
def verify_jwt_view(request):
    """API de vérification JWT"""
    token = request.data.get("jwt")
    if not token:
        return Response({"detail": "jwt is required"}, status=status.HTTP_400_BAD_REQUEST)

    valid, data = verify_jwt(token)
    if not valid:
        return Response({"valid": False, "reason": data}, status=status.HTTP_400_BAD_REQUEST)

    return Response({"valid": True, "claims": data})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_user_apps(request):
    """API des applications utilisateur"""
    apps = Application.objects.filter(userapplication__user=request.user).distinct()
    serializer = ApplicationSerializer(apps, many=True)
    return Response(serializer.data)


# Nouvelle vue pour obtenir un verset aléatoire via API
@api_view(["GET"])
def random_bible_verse(request):
    """API pour obtenir un verset biblique aléatoire"""
    verse_text, verse_ref = get_random_verse()
    return Response({
        "verse": verse_text,
        "reference": verse_ref
    })