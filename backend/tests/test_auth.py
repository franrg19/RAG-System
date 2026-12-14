import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.auth import servicio
from app.models import Sesion, Usuario
from tests.conftest import PASSWORD

NUEVA = "otra contraseña larga"


def login(cliente, usuario="ana", password=PASSWORD):
    return cliente.post("/api/auth/login", json={"usuario": usuario, "password": password})


def fallar(cliente, veces, usuario="ana"):
    for _ in range(veces):
        assert login(cliente, usuario, "incorrecta").status_code == 401


# --- Entrada ---


def test_login_correcto_con_cookie_segura(navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    r = login(c, "  ANA ")
    assert r.json() == {
        "usuario": "ana", "rol": "recepcion", "debe_cambiar_password": False, "minutos_inactividad": 30,
    }  # fmt: skip
    cookie = r.headers["set-cookie"].lower()
    assert all(a in cookie for a in ("httponly", "secure", "samesite=strict"))
    assert c.get("/api/auth/yo").status_code == 200


def test_el_error_no_revela_que_falla(navegador, crear_usuario):
    crear_usuario("ana")
    crear_usuario("baja", activo=False)
    crear_usuario("bloqueada", bloqueado_hasta=datetime.now(UTC) + timedelta(minutes=5))
    c = navegador()
    respuestas = [
        login(c, "ana", "incorrecta"),
        login(c, "no.existe"),
        login(c, "baja"),
        login(c, "bloqueada"),
    ]
    assert {(r.status_code, r.text) for r in respuestas} == {(401, '{"detail":"Usuario o contraseña incorrectos"}')}
    assert not any("set-cookie" in r.headers for r in respuestas)


def test_contrasenas_y_tokens_solo_se_guardan_con_hash(db, navegador, crear_usuario):
    usuario = crear_usuario("ana")
    c = navegador()
    login(c)
    assert usuario.hash_password.startswith("$argon2id$")
    assert db.scalar(select(Sesion.hash_token)) != c.cookies["sesion"]


# --- Bloqueo ---


def test_se_bloquea_al_quinto_fallo_aunque_luego_acierte(navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    fallar(c, 5)
    assert login(c).status_code == 401


def test_cuatro_fallos_no_bloquean_y_acertar_reinicia_la_cuenta(navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    for _ in range(2):
        fallar(c, 4)
        assert login(c).status_code == 200


def test_el_bloqueo_termina_solo_y_la_cuenta_empieza_de_cero(db, navegador, crear_usuario):
    usuario = crear_usuario("ana")
    c = navegador()
    fallar(c, 5)
    usuario.bloqueado_hasta = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    fallar(c, 1)
    assert login(c).status_code == 200


# --- Sesión ---


def test_caduca_por_inactividad(db, navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    login(c)

    def inactiva(minutos):
        db.execute(update(Sesion).values(ultima_actividad=datetime.now(UTC) - timedelta(minutes=minutos)))
        db.commit()
        db.expire_all()

    inactiva(29)
    assert c.get("/api/auth/yo").status_code == 200  # y con esto se renueva
    assert db.scalar(select(Sesion.ultima_actividad)) > datetime.now(UTC) - timedelta(minutes=1)
    inactiva(31)
    assert c.get("/api/auth/yo").status_code == 401


def test_caduca_a_las_12_horas_aunque_haya_actividad(db, navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    login(c)
    db.execute(update(Sesion).values(expira_en=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert c.get("/api/auth/yo").status_code == 401


def test_cerrar_sesion_la_invalida_en_el_servidor(navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    login(c)
    token = c.cookies["sesion"]
    assert c.post("/api/auth/logout").status_code == 204
    assert "sesion" not in c.cookies
    c.cookies.set("sesion", token)  # alguien que hubiera copiado la cookie
    assert c.get("/api/auth/yo").status_code == 401


# --- Cambio de contraseña ---


def cambiar(cliente, actual=PASSWORD, nueva=NUEVA):
    return cliente.post("/api/auth/cambiar-password", json={"actual": actual, "nueva": nueva})


def test_con_contrasena_temporal_solo_se_puede_cambiarla(navegador, crear_usuario):
    crear_usuario("ana", "admin", debe_cambiar_password=True)
    c = navegador()
    assert login(c).json()["debe_cambiar_password"] is True
    assert c.post("/api/ask", json={"pregunta": "¿Horario?"}).status_code == 403
    assert c.get("/api/admin/usuarios").status_code == 403
    assert cambiar(c).json()["debe_cambiar_password"] is False
    assert c.get("/api/admin/usuarios").status_code == 200


def test_cambiarla_cierra_las_demas_sesiones(navegador, crear_usuario):
    crear_usuario("ana")
    c, otro = navegador(), navegador()
    login(c)
    login(otro)
    assert cambiar(c).status_code == 200
    assert c.get("/api/auth/yo").status_code == 200
    assert otro.get("/api/auth/yo").status_code == 401
    assert login(otro).status_code == 401
    assert login(otro, password=NUEVA).status_code == 200


@pytest.mark.parametrize(
    ("nueva", "mensaje"),
    [("corta1234", "al menos 10"), ("x" * 129, "128"), (PASSWORD, "distinta"), ("Ana.Lopez.1", "igual que el usuario")],
)
def test_contrasenas_nuevas_no_validas(navegador, crear_usuario, nueva, mensaje):
    crear_usuario("ana.lopez.1")
    c = navegador()
    login(c, "ana.lopez.1")
    r = cambiar(c, nueva=nueva)
    assert r.status_code == 400 and mensaje in r.json()["detail"]
    assert login(c, "ana.lopez.1").status_code == 200  # sigue valiendo la anterior


def test_adivinar_la_actual_desde_una_sesion_abierta_tambien_bloquea(navegador, crear_usuario):
    crear_usuario("ana")
    c = navegador()
    login(c)
    for _ in range(5):
        assert cambiar(c, actual="incorrecta").status_code == 400
    assert c.get("/api/auth/yo").status_code == 401
    assert login(c).status_code == 401


# --- Roles ---

RUTAS_ADMIN = [
    ("GET", "/api/admin/usuarios", None),
    ("POST", "/api/admin/usuarios", {"usuario": "intruso", "rol": "admin"}),
    ("PATCH", "/api/admin/usuarios/1", {"activo": False}),
    ("POST", "/api/admin/usuarios/1/resetear-password", None),
]


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), RUTAS_ADMIN)
def test_el_panel_es_solo_para_admin(navegador, entrar, metodo, ruta, cuerpo):
    assert navegador().request(metodo, ruta, json=cuerpo).status_code == 401
    assert entrar("recepcion").request(metodo, ruta, json=cuerpo).status_code == 403


def test_todas_las_rutas_exigen_sesion_salvo_las_publicas(navegador):
    """Protege también las rutas que se añadan en fases futuras."""
    c = navegador()
    publicas = {"/api/auth/login", "/api/auth/logout", "/api/salud", "/api/configuracion"}
    rutas = [
        (metodo.upper(), ruta)
        for ruta, metodos in c.get("/openapi.json").json()["paths"].items()
        for metodo in metodos
        if ruta not in publicas
    ]
    assert len(rutas) >= 7
    for metodo, ruta in rutas:
        assert c.request(metodo, re.sub(r"{\w+}", "1", ruta)).status_code == 401, ruta


# --- Gestión de usuarios ---


def test_alta_primer_acceso_y_reseteo(entrar, navegador):
    admin = entrar("admin")
    r = admin.post("/api/admin/usuarios", json={"usuario": "Eva@Clinica.es", "rol": "recepcion"})
    assert r.status_code == 201
    creada = r.json()
    assert creada["usuario"]["usuario"] == "eva@clinica.es"
    assert admin.post("/api/admin/usuarios", json={"usuario": "eva@clinica.es", "rol": "admin"}).status_code == 400

    eva = navegador()
    assert login(eva, "eva@clinica.es", creada["password_temporal"]).json()["debe_cambiar_password"] is True
    assert cambiar(eva, creada["password_temporal"]).status_code == 200

    fallar(navegador(), 5, "eva@clinica.es")
    r = admin.post(f"/api/admin/usuarios/{creada['usuario']['id']}/resetear-password").json()
    assert r["usuario"]["bloqueado"] is False
    assert eva.get("/api/auth/yo").status_code == 401
    assert login(eva, "eva@clinica.es", NUEVA).status_code == 401
    assert login(eva, "eva@clinica.es", r["password_temporal"]).json()["debe_cambiar_password"] is True


def test_desactivar_expulsa_al_momento_y_se_puede_reactivar(entrar, navegador, crear_usuario):
    admin = entrar("admin")
    ana = crear_usuario("ana")
    c = navegador()
    login(c)
    ruta = f"/api/admin/usuarios/{ana.id}"
    assert admin.patch(ruta, json={"activo": False}).json()["activo"] is False
    assert c.get("/api/auth/yo").status_code == 401
    assert login(c).status_code == 401
    admin.patch(ruta, json={"activo": True})
    assert login(c).status_code == 200


def test_un_admin_no_puede_desactivarse(entrar, db):
    admin = entrar("admin")
    yo = db.scalar(select(Usuario.id).where(Usuario.rol == "admin"))
    assert admin.patch(f"/api/admin/usuarios/{yo}", json={"activo": False}).status_code == 400


def test_los_errores_de_validacion_no_repiten_lo_enviado(navegador):
    r = login(navegador(), password="secreto" * 200)
    assert r.status_code == 422
    assert "secreto" not in r.text


# --- Administrador inicial ---


def ajustes(monkeypatch, **cambios):
    nuevos = servicio.get_settings().model_copy(update=cambios)
    monkeypatch.setattr(servicio, "get_settings", lambda: nuevos)


def test_admin_inicial_solo_se_crea_una_vez(db, monkeypatch, navegador):
    ajustes(monkeypatch, admin_user="Jefa", admin_password=PASSWORD)
    assert servicio.crear_admin_inicial(db) is True
    assert login(navegador(), "jefa").json() | {"minutos_inactividad": 0} == {
        "usuario": "jefa", "rol": "admin", "debe_cambiar_password": True, "minutos_inactividad": 0,
    }  # fmt: skip
    ajustes(monkeypatch, admin_user="otra", admin_password=PASSWORD)
    assert servicio.crear_admin_inicial(db) is False


@pytest.mark.parametrize("campos", [{"admin_password": ""}, {"admin_password": "corta"}, {"admin_user": ""}])
def test_no_arranca_con_un_admin_inicial_no_valido(db, monkeypatch, campos):
    ajustes(monkeypatch, **({"admin_user": "jefa", "admin_password": PASSWORD} | campos))
    with pytest.raises(RuntimeError, match="ADMIN_"):
        servicio.crear_admin_inicial(db)
