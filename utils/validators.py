import re
import logging

logging.basicConfig(level=logging.DEBUG)

def validate_username(username):
    if not username:
        logging.error("El nombre de usuario es requerido.")
        return False, "El nombre de usuario es requerido."
    if len(username) < 3:
        logging.error("El nombre de usuario debe tener al menos 3 caracteres.")
        return False, "El nombre de usuario debe tener al menos 3 caracteres."
    if not re.match("^[a-zA-Z0-9_]+$", username):
        logging.error("El nombre de usuario solo puede contener letras, números y guiones bajos.")
        return False, "El nombre de usuario solo puede contener letras, números y guiones bajos."
    return True, ""

def validate_password(password):
    if not password:
        logging.error("La contraseña es requerida.")
        return False, "La contraseña es requerida."
    if len(password) < 6:
        logging.error("La contraseña debe tener al menos 6 caracteres.")
        return False, "La contraseña debe tener al menos 6 caracteres."
    if not re.search("[A-Z]", password):
        logging.error("La contraseña debe contener al menos una letra mayúscula.")
        return False, "La contraseña debe contener al menos una letra mayúscula."
    if not re.search("[0-9]", password):
        logging.error("La contraseña debe contener al menos un número.")
        return False, "La contraseña debe contener al menos un número."
    return True, ""

def validate_role(role):
    valid_roles = {"admin", "guest", "classifier", None}
    if role not in valid_roles:
        logging.error(f"El rol debe ser uno de los siguientes: {', '.join(valid_roles)}")
        return False, f"El rol debe ser uno de los siguientes: {', '.join(valid_roles)}"
    return True, ""

def validate_rut(rut):
    if not rut:
        logging.error("El RUT es obligatorio.")
        return False, "El RUT es obligatorio."
    rut = rut.replace(".", "").replace("-", "").strip()
    if not rut[:-1].isdigit() or len(rut) < 2:
        logging.error("El RUT debe contener solo números y un dígito verificador.")
        return False, "El RUT debe contener solo números y un dígito verificador."
    number, dv = rut[:-1], rut[-1].upper()
    if dv not in "0123456789K":
        logging.error("Dígito verificador inválido.")
        return False, "Dígito verificador inválido."
    total = 0
    factor = 2
    for digit in reversed(number):
        total += int(digit) * factor
        factor = factor + 1 if factor < 7 else 2
    remainder = total % 11
    expected_dv = str(11 - remainder) if remainder != 0 else "0"
    if remainder == 1:
        expected_dv = "K"
    if dv != expected_dv:
        logging.error("Dígito verificador incorrecto.")
        return False, "Dígito verificador incorrecto."
    return True, ""