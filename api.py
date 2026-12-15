import json
import os
import re
from datetime import date, datetime, timezone
from urllib.request import Request as URLRequest, urlopen
from urllib.error import HTTPError, URLError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from typing import Literal

from auth import (
    AuthStorageUnavailable,
    AuthenticatedSession,
    AuthRepository,
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    create_login_session,
    get_auth_repository,
    resolve_session,
    verify_csrf_token,
)
from database import (
    AdminStatusUnavailable,
    get_products,
    get_all_products,
    get_product_by_id,
    get_admin_system_status,
    get_admin_analytics,
    get_data_analisis_produk,
    get_ringkasan_penjualan,
    get_data_penjualan_produk,
    get_omzet_harian,
    get_ringkasan_omzet_7_hari,
    get_rentang_penjualan_hari,
    tambah_produk as simpan_produk,
    update_produk,
    ubah_stok_produk,
    ubah_status_produk,
    hapus_atau_nonaktifkan_produk,
    simpan_transaksi,
    get_riwayat_transaksi,
    get_detail_transaksi,
    get_riwayat_transaksi_user,
    get_detail_transaksi_user,
)
from password_hashing import PasswordInputError
from user_management import (
    UserManagementError,
    create_cashier,
    create_user,
    list_cashiers,
    list_users,
    reset_cashier_password,
    reset_user_password,
    set_cashier_active,
    set_user_active,
    update_cashier,
    update_user_email,
)

class ProdukInput(BaseModel):
    nama: str
    harga: int = Field(gt=0)
    stok: int = Field(ge=0)

    @field_validator("nama")
    @classmethod
    def validasi_nama(cls, nilai):
        if not nilai.strip():
            raise ValueError("Nama produk tidak boleh kosong.")

        return nilai.strip()


class ProdukUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nama: str
    harga: int = Field(gt=0)

    @field_validator("nama")
    @classmethod
    def validasi_nama(cls, nilai):
        if not nilai.strip():
            raise ValueError("Nama produk tidak boleh kosong.")

        return nilai.strip()


class PenyesuaianStokInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operasi: Literal["tambah", "kurangi"]
    jumlah: int = Field(gt=0)


class DetailTransaksiInput(BaseModel):
    produk_id: int
    jumlah: int = Field(gt=0)

class TransaksiInput(BaseModel):
    items: list[DetailTransaksiInput] = Field(min_length=1)
    uang_dibayar: int = Field(ge=0)

class RiwayatPesanAI(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def validasi_konten(cls, nilai):
        if not nilai.strip():
            raise ValueError("Pesan riwayat tidak boleh kosong.")
        return nilai.strip()


class PertanyaanAI(BaseModel):
    pertanyaan: str = Field(min_length=1, max_length=1000)
    riwayat: list[RiwayatPesanAI] = Field(default_factory=list, max_length=10)

    @field_validator("pertanyaan")
    @classmethod
    def validasi_pertanyaan(cls, nilai):
        if not nilai.strip():
            raise ValueError("Pertanyaan tidak boleh kosong.")
        return nilai.strip()


class RekomendasiInput(BaseModel):
    nama_produk: str = Field(min_length=1, max_length=255)

    @field_validator("nama_produk")
    @classmethod
    def validasi_nama_produk(cls, nilai):
        if not nilai.strip():
            raise ValueError("Nama produk tidak boleh kosong.")
        return nilai.strip()


class LoginInput(BaseModel):
    email: str
    password: SecretStr


class UserCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: SecretStr
    role: Literal["admin"]

    @field_validator("email")
    @classmethod
    def validasi_email(cls, nilai):
        nilai = nilai.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", nilai):
            raise ValueError("Format email tidak valid.")
        return nilai


class UserEmailUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def validasi_email(cls, nilai):
        nilai = nilai.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", nilai):
            raise ValueError("Format email tidak valid.")
        return nilai


class UserActiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class UserPasswordResetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr


class CashierCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr

    @field_validator("full_name")
    @classmethod
    def validasi_nama_lengkap(cls, nilai):
        nilai = nilai.strip()
        if not nilai:
            raise ValueError("Nama lengkap wajib diisi.")
        return nilai

    @field_validator("email")
    @classmethod
    def validasi_email(cls, nilai):
        nilai = nilai.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", nilai):
            raise ValueError("Format email tidak valid.")
        return nilai


class CashierUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=254)

    @field_validator("full_name")
    @classmethod
    def validasi_nama_lengkap(cls, nilai):
        nilai = nilai.strip()
        if not nilai:
            raise ValueError("Nama lengkap wajib diisi.")
        return nilai

    @field_validator("email")
    @classmethod
    def validasi_email(cls, nilai):
        nilai = nilai.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", nilai):
            raise ValueError("Format email tidak valid.")
        return nilai


app = FastAPI()
OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://172.30.240.1:11434/api/chat"
)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_TIMEOUT_SECONDS = 60

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)


def _auth_storage_unavailable():
    raise HTTPException(
        status_code=503,
        detail="Penyimpanan autentikasi belum tersedia.",
    )


def get_authenticated_session(
    request: Request,
    repository: AuthRepository = Depends(get_auth_repository),
) -> AuthenticatedSession:
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_token:
        raise HTTPException(
            status_code=401,
            detail="Autentikasi diperlukan.",
        )

    try:
        identity = resolve_session(repository, session_token)
    except AuthStorageUnavailable:
        _auth_storage_unavailable()

    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="Sesi tidak valid atau telah berakhir.",
        )
    return identity


def require_admin(
    identity: AuthenticatedSession = Depends(get_authenticated_session),
) -> AuthenticatedSession:
    if identity.user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Akses khusus admin.",
        )
    return identity


def require_cashier(
    identity: AuthenticatedSession = Depends(get_authenticated_session),
) -> AuthenticatedSession:
    if identity.user.role != "cashier":
        raise HTTPException(
            status_code=403,
            detail="Fitur ini hanya dapat diakses kasir.",
        )
    return identity


def require_csrf_token(
    request: Request,
    identity: AuthenticatedSession = Depends(get_authenticated_session),
) -> None:
    if not verify_csrf_token(
        identity,
        request.headers.get("X-CSRF-Token"),
    ):
        raise HTTPException(
            status_code=403,
            detail="Token CSRF tidak valid.",
        )


def require_admin_mutation(
    identity: AuthenticatedSession = Depends(require_admin),
    _: None = Depends(require_csrf_token),
) -> AuthenticatedSession:
    return identity


def require_cashier_mutation(
    identity: AuthenticatedSession = Depends(require_cashier),
    _: None = Depends(require_csrf_token),
) -> AuthenticatedSession:
    return identity


@app.post("/auth/login")
def login(
    data: LoginInput,
    response: Response,
    repository: AuthRepository = Depends(get_auth_repository),
):
    try:
        login_session = create_login_session(
            repository,
            data.email,
            data.password.get_secret_value(),
        )
    except AuthStorageUnavailable:
        _auth_storage_unavailable()

    if login_session is None:
        raise HTTPException(
            status_code=401,
            detail="Email atau password tidak valid.",
        )

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=login_session.session_token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=True,
        samesite="strict",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "user": {
            "id": login_session.user.user_id,
            "email": login_session.user.email,
            "role": login_session.user.role,
        },
        "csrf_token": login_session.csrf_token,
        "expires_at": login_session.expires_at.isoformat(),
    }


@app.get("/auth/me")
def session_user(
    response: Response,
    identity: AuthenticatedSession = Depends(get_authenticated_session),
):
    response.headers["Cache-Control"] = "no-store"
    return {
        "id": identity.user.user_id,
        "email": identity.user.email,
        "role": identity.user.role,
    }


@app.post(
    "/auth/logout",
    dependencies=[
        Depends(get_authenticated_session),
        Depends(require_csrf_token),
    ],
)
def logout(
    response: Response,
    identity: AuthenticatedSession = Depends(get_authenticated_session),
    repository: AuthRepository = Depends(get_auth_repository),
):
    try:
        repository.revoke_session(
            identity.session_hash,
            datetime.now(timezone.utc),
        )
    except AuthStorageUnavailable:
        _auth_storage_unavailable()

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Sesi berhasil diakhiri."}


@app.get(
    "/admin/status",
    dependencies=[Depends(require_admin)]
)
def status_admin(response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        status = get_admin_system_status()
    except AdminStatusUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    fitur_disponibel = status["schema_complete"]
    return {
        **status,
        "mutasi_produk_diizinkan": fitur_disponibel,
        "fitur_admin_disponibel": fitur_disponibel,
    }


@app.get("/admin/produk", dependencies=[Depends(require_admin)])
def baca_semua_produk_admin(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return get_all_products()


@app.patch(
    "/admin/produk/{produk_id}/status",
    dependencies=[Depends(require_admin_mutation)],
)
def ubah_status_produk_admin(produk_id: int, aktif: bool, response: Response):
    if not ubah_status_produk(produk_id, aktif):
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Status produk berhasil diperbarui."}


@app.get("/admin/pengguna", dependencies=[Depends(require_admin)])
def baca_pengguna_admin(response: Response, q: str | None = None):
    response.headers["Cache-Control"] = "no-store"
    return list_users(q[:100] if q else None)


@app.post(
    "/admin/pengguna",
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
)
def tambah_pengguna_admin(data: UserCreateInput, response: Response):
    try:
        user_id = create_user(
            data.email,
            data.password.get_secret_value(),
            data.role,
        )
    except PasswordInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    response.headers["Cache-Control"] = "no-store"
    return {"id": user_id, "pesan": "Akun berhasil dibuat."}


@app.get("/admin/kasir", dependencies=[Depends(require_admin)])
def baca_kasir_admin(
    response: Response,
    q: str | None = None,
    is_active: bool | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    return list_cashiers(q.strip()[:100] if q and q.strip() else None, is_active)


@app.post(
    "/admin/kasir",
    status_code=201,
    dependencies=[Depends(require_admin_mutation)],
)
def tambah_kasir_admin(data: CashierCreateInput, response: Response):
    try:
        user_id = create_cashier(
            data.full_name,
            data.email,
            data.password.get_secret_value(),
        )
    except PasswordInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    response.headers["Cache-Control"] = "no-store"
    return {"id": user_id, "pesan": "Akun kasir berhasil dibuat."}


@app.patch(
    "/admin/kasir/{user_id}",
    dependencies=[Depends(require_admin_mutation)],
)
def perbarui_kasir_admin(
    user_id: int,
    data: CashierUpdateInput,
    response: Response,
):
    try:
        updated = update_cashier(user_id, data.full_name, data.email)
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun kasir tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Data kasir berhasil diperbarui."}


@app.patch(
    "/admin/kasir/{user_id}/status",
    dependencies=[Depends(require_admin_mutation)],
)
def ubah_status_kasir_admin(
    user_id: int,
    data: UserActiveInput,
    response: Response,
):
    try:
        updated = set_cashier_active(user_id, data.is_active)
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun kasir tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Status akun kasir berhasil diperbarui."}


@app.post(
    "/admin/kasir/{user_id}/reset-password",
    dependencies=[Depends(require_admin_mutation)],
)
def reset_password_kasir_admin(
    user_id: int,
    data: UserPasswordResetInput,
    response: Response,
):
    try:
        updated = reset_cashier_password(
            user_id,
            data.password.get_secret_value(),
        )
    except PasswordInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun kasir tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Password kasir direset dan seluruh sesi dicabut."}


@app.patch(
    "/admin/pengguna/{user_id}/email",
    dependencies=[Depends(require_admin_mutation)],
)
def ubah_email_pengguna_admin(
    user_id: int,
    data: UserEmailUpdateInput,
    response: Response,
):
    try:
        updated = update_user_email(user_id, data.email)
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Email akun berhasil diperbarui."}


@app.patch(
    "/admin/pengguna/{user_id}/status",
    dependencies=[Depends(require_admin_mutation)],
)
def ubah_status_pengguna_admin(
    user_id: int,
    data: UserActiveInput,
    response: Response,
    identity: AuthenticatedSession = Depends(require_admin),
):
    try:
        updated = set_user_active(
            user_id,
            data.is_active,
            identity.user.user_id,
        )
    except UserManagementError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Status akun berhasil diperbarui."}


@app.post(
    "/admin/pengguna/{user_id}/reset-password",
    dependencies=[Depends(require_admin_mutation)],
)
def reset_password_pengguna_admin(
    user_id: int,
    data: UserPasswordResetInput,
    response: Response,
):
    try:
        updated = reset_user_password(user_id, data.password.get_secret_value())
    except PasswordInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not updated:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    response.headers["Cache-Control"] = "no-store"
    return {"pesan": "Password direset dan seluruh sesi akun dicabut."}


@app.get(
    "/admin/analisis",
    dependencies=[Depends(require_admin)],
)
@app.get(
    "/admin/dashboard",
    dependencies=[Depends(require_admin)],
)
def baca_analisis_admin(
    response: Response,
    from_date: date | None = None,
    to_date: date | None = None,
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(
            status_code=422,
            detail="Tanggal awal tidak boleh melewati tanggal akhir.",
        )
    response.headers["Cache-Control"] = "no-store"
    analysis = get_admin_analytics(from_date, to_date)
    return {
        **analysis,
        "ringkasan": {
            "jumlah_transaksi": analysis["jumlah_transaksi"],
            "total_omzet": analysis["total_omzet"],
            "rata_rata_transaksi": analysis["rata_rata_transaksi"],
        },
        "produk": analysis["produk_terlaris"],
        "omzet_harian": analysis["tren_harian"],
    }


@app.get(
    "/admin/prediksi",
    dependencies=[Depends(require_admin)],
)
def baca_prediksi_admin(response: Response):
    from machine_learning.prediksi_produk import prediksi_semua_produk

    response.headers["Cache-Control"] = "no-store"
    return {
        "metode": "Moving Average 3 hari",
        "periode": "1 hari setelah tanggal data terakhir",
        "hasil": prediksi_semua_produk(),
    }


@app.post(
    "/admin/rekomendasi",
    dependencies=[Depends(require_admin_mutation)],
)
def baca_rekomendasi_admin(data: RekomendasiInput, response: Response):
    from machine_learning.rekomendasi_produk import analisis_rekomendasi

    response.headers["Cache-Control"] = "no-store"
    return {
        "nama_produk": data.nama_produk,
        **analisis_rekomendasi(data.nama_produk),
    }


@app.get("/")
def halaman_utama():
    return {
        "pesan": "API Kasir AI berhasil dijalankan!"
    }

@app.get("/produk", dependencies=[Depends(get_authenticated_session)])
def tampilkan_produk():
    produk = get_products()
    return produk

@app.get(
    "/produk/{produk_id}",
)
def tampilkan_produk_berdasarkan_id(
    produk_id: int,
    identity: AuthenticatedSession = Depends(get_authenticated_session),
):
    produk = get_product_by_id(produk_id)

    if (
        produk is None
        or (
            identity.user.role == "cashier"
            and not bool(produk.get("aktif"))
        )
    ):
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    return produk

@app.post(
    "/produk",
    status_code=201,
    dependencies=[Depends(require_admin_mutation)]
)
def tambah_produk(produk: ProdukInput):
    produk_id = simpan_produk(
        produk.nama,
        produk.harga,
        produk.stok
    )

    produk_baru = get_product_by_id(produk_id)

    return {
        "pesan": "Produk berhasil ditambahkan",
        "data": produk_baru
    }

@app.put(
    "/produk/{produk_id}",
    dependencies=[Depends(require_admin_mutation)]
)
def ubah_produk(produk_id: int, produk: ProdukUpdateInput):
    if not update_produk(produk_id, produk.nama, produk.harga):
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    produk_diperbarui = get_product_by_id(produk_id)
    if produk_diperbarui is None:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    return {
        "pesan": "Produk berhasil diperbarui",
        "data": produk_diperbarui
    }


@app.post(
    "/produk/{produk_id}/stok",
    dependencies=[Depends(require_admin_mutation)]
)
def sesuaikan_stok_produk(
    produk_id: int,
    perubahan: PenyesuaianStokInput
):
    try:
        stok_baru = ubah_stok_produk(
            produk_id,
            perubahan.jumlah,
            perubahan.operasi
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))

    if stok_baru is None:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    return {
        "pesan": "Stok produk berhasil diperbarui",
        "data": {"id": produk_id, "stok": stok_baru}
    }


@app.delete(
    "/produk/{produk_id}",
    dependencies=[Depends(require_admin_mutation)]
)
def hapus_produk_api(produk_id: int):
    aksi = hapus_atau_nonaktifkan_produk(produk_id)
    if aksi is None:
        raise HTTPException(
            status_code=404,
            detail="Produk tidak ditemukan"
        )

    if aksi == "dinonaktifkan":
        return {
            "pesan": "Produk memiliki riwayat transaksi dan berhasil dinonaktifkan",
            "aksi": aksi,
            "id": produk_id
        }

    return {
        "pesan": "Produk berhasil dihapus permanen",
        "aksi": aksi,
        "id": produk_id
    }

def _proses_transaksi(transaksi: TransaksiInput, kasir_user_id: int):
    daftar_barang = []
    total = 0
    
    for item in transaksi.items:
        produk = get_product_by_id(item.produk_id)

        if produk is None:
            raise HTTPException(
                status_code=404,
                detail=f"Produk dengan ID {item.produk_id} tidak ditemukan."
            )

        if produk["aktif"] == 0:
            raise HTTPException(
                status_code=400,
                detail=f"Produk {produk['nama']} sudah tidak aktif."
            )

        if item.jumlah <= 0:
            raise HTTPException(
                status_code=400,
                detail="Jumlah barang harus lebih dari 0."
            )

        harga = produk["harga"]
        jumlah = item.jumlah
        subtotal = harga * jumlah

        barang = {
            "produk_id": produk["id"],
            "nama": produk["nama"],
            "harga": harga,
            "jumlah": jumlah,
            "subtotal": subtotal
        }

        daftar_barang.append(barang)
        total += subtotal

    uang_diterima = transaksi.uang_dibayar

    if uang_diterima < total:
        raise HTTPException(
            status_code=400,
            detail="Uang pembayaran kurang."
        )

    kembalian = uang_diterima - total

    try:
        transaksi_id = simpan_transaksi(
            daftar_barang,
            total,
            uang_diterima,
            kembalian,
            kasir_user_id=kasir_user_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    return {
        "pesan": "Transaksi berhasil disimpan",
        "transaksi_id": transaksi_id,
        "total": total,
        "uang_diterima": uang_diterima,
        "kembalian": kembalian
    }


@app.post(
    "/transaksi",
    status_code=201,
)
def buat_transaksi(
    transaksi: TransaksiInput,
    identity: AuthenticatedSession = Depends(require_cashier_mutation),
):
    return _proses_transaksi(transaksi, identity.user.user_id)


@app.get("/transaksi", dependencies=[Depends(require_admin)])
def baca_riwayat_transaksi(
    from_date: date | None = None,
    to_date: date | None = None,
    q: str | None = None,
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(
            status_code=422,
            detail="Tanggal awal tidak boleh melewati tanggal akhir.",
        )
    return get_riwayat_transaksi(
        from_date,
        to_date,
        q[:100] if q else None,
    )


@app.get("/transaksi/milik-saya")
def baca_riwayat_transaksi_kasir(
    identity: AuthenticatedSession = Depends(require_cashier),
    from_date: date | None = None,
    to_date: date | None = None,
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(
            status_code=422,
            detail="Tanggal awal tidak boleh melewati tanggal akhir.",
        )
    return get_riwayat_transaksi_user(
        identity.user.user_id,
        from_date,
        to_date,
    )


@app.get("/transaksi/milik-saya/{transaksi_id}")
def baca_detail_transaksi_kasir(
    transaksi_id: int,
    identity: AuthenticatedSession = Depends(require_cashier),
):
    detail = get_detail_transaksi_user(
        transaksi_id,
        identity.user.user_id,
    )
    if not detail:
        raise HTTPException(
            status_code=404,
            detail="Transaksi tidak ditemukan.",
        )
    return detail


@app.get(
    "/transaksi/{transaksi_id}",
    dependencies=[Depends(require_admin)]
)
def baca_detail_transaksi(transaksi_id: int):
    detail = get_detail_transaksi(transaksi_id)

    if not detail:
        raise HTTPException(
            status_code=404,
            detail="Transaksi tidak ditemukan."
        )

    return detail


def _ada_frasa(teks, frasa):
    return any(
        re.search(rf"\b{re.escape(item)}\b", teks)
        for item in frasa
    )


def _meminta_unit_terjual(teks):
    return _ada_frasa(
        teks,
        (
            "unit terjual",
            "unit yang terjual",
            "jumlah terjual",
            "jumlah unit terjual",
            "jumlah produk terjual",
            "jumlah produk yang terjual",
            "banyak produk terjual",
            "banyak produk yang terjual",
        )
    )


def _menyebut_produk_tertentu(teks):
    kata_umum = {
        "apa",
        "mana",
        "yang",
        "dan",
        "atau",
        "serta",
        "dengan",
        "untuk",
        "pada",
        "dari",
        "produk",
        "barang",
        "item",
        "total",
        "jumlah",
        "semua",
        "seluruh",
        "tertentu",
        "terlaris",
        "terbanyak",
        "terendah",
        "tertinggi",
        "terbesar",
        "tinggi",
        "rendah",
        "banyak",
        "terjual",
        "paling",
        "aktif",
        "tersedia",
        "toko",
        "usaha",
        "dalam",
        "sepanjang",
        "terakhir",
        "terbaru",
        "hari",
        "minggu",
        "seminggu",
        "sepekan",
        "pekan",
        "bulan",
        "sebulan",
        "tahun",
        "setahun",
        "mingguan",
        "harian",
        "tahunan",
        "ini",
        "lalu",
        "kemarin",
    }
    pola_produk = re.compile(
        r"\b(?:produk|barang|item)\s+([a-z][\w-]*)\b"
    )
    pola_setelah_metrik = re.compile(
        r"\b(?:unit(?:\s+yang)?\s+terjual|jumlah(?:\s+unit)?\s+terjual|"
        r"penjualan|omzet|pendapatan)\s+"
        r"(?:(?:dari|untuk|pada|atas)\s+)?"
        r"(?:(?:produk|barang|item)\s+)?"
        r"([a-z][\w-]*)\b"
    )
    pola_sebelum_konjungsi = re.compile(
        r"\bstok\s+([a-z][\w-]*)\s+dan\s+"
        r"(?:unit(?:\s+yang)?\s+terjual|jumlah(?:\s+unit)?\s+terjual|"
        r"penjualan)\b"
    )

    return any(
        match.group(1) not in kata_umum
        for pola in (
            pola_produk,
            pola_setelah_metrik,
            pola_sebelum_konjungsi,
        )
        for match in pola.finditer(teks)
    )


def _produk_terlaris(analisis_produk):
    analisis_produk = analisis_produk or []
    jumlah_tertinggi = max(
        (
            int(produk.get("total_terjual") or 0)
            for produk in analisis_produk
        ),
        default=0,
    )

    if jumlah_tertinggi <= 0:
        return [], 0

    produk_terlaris = sorted(
        [
            produk
            for produk in analisis_produk
            if int(produk.get("total_terjual") or 0) == jumlah_tertinggi
        ],
        key=lambda produk: (
            produk["nama"].casefold(),
            produk["nama"],
        ),
    )
    return produk_terlaris, jumlah_tertinggi


def _produk_pendapatan_tertinggi(analisis_produk):
    analisis_produk = analisis_produk or []
    pendapatan_tertinggi = max(
        (
            produk.get("total_pendapatan") or 0
            for produk in analisis_produk
        ),
        default=0,
    )

    if pendapatan_tertinggi <= 0:
        return [], 0

    produk_tertinggi = sorted(
        [
            produk
            for produk in analisis_produk
            if (produk.get("total_pendapatan") or 0)
            == pendapatan_tertinggi
        ],
        key=lambda produk: (
            produk["nama"].casefold(),
            produk["nama"],
        ),
    )
    return produk_tertinggi, pendapatan_tertinggi


def _tanya_ai_kasir(data: PertanyaanAI, kasir_user_id: int):
    produk_tersedia = [
        {
            "nama": produk["nama"],
            "harga": produk["harga"],
            "stok": produk["stok"],
        }
        for produk in get_products()
    ]
    instruksi = """
    Kamu adalah AI Assistant operasional untuk kasir.
    Jawab dalam bahasa Indonesia dan gunakan hanya katalog produk yang
    diberikan, riwayat transaksi milik kasir yang diberikan jika tersedia,
    serta panduan operasional umum.
    Kamu hanya boleh membantu mencari produk, harga, stok, menghitung
    transaksi secara informatif, dan menjelaskan langkah operasional kasir.
    Jangan mengakses, menyimpulkan, atau mengarang omzet, transaksi,
    analisis bisnis, prediksi, atau rekomendasi admin.
    Jangan mengubah stok atau membuat transaksi; arahkan pengguna ke
    kontrol POS resmi untuk melakukan tindakan.
    Jika data produk tidak cukup, nyatakan bahwa informasi tidak tersedia.
    Jika konteks riwayat transaksi tersedia, gunakan hanya riwayat milik
    kasir yang sedang masuk. Jangan menyimpulkan transaksi kasir lain atau
    metrik seluruh toko dari konteks tersebut.
    """
    context = {"produk_aktif": produk_tersedia}
    if _ada_frasa(
        data.pertanyaan.lower(),
        ("transaksi", "riwayat", "pembayaran", "kembalian"),
    ):
        rows = get_riwayat_transaksi_user(kasir_user_id)
        recent_transactions = {}
        for row in rows:
            transaction_id = row["id"]
            if transaction_id not in recent_transactions:
                recent_transactions[transaction_id] = {
                    "id": transaction_id,
                    "tanggal": row["tanggal"],
                    "total": row["total"],
                    "uang_diterima": row["uang_diterima"],
                    "kembalian": row["kembalian"],
                    "items": [],
                }
            if row.get("nama"):
                recent_transactions[transaction_id]["items"].append({
                    "nama": row["nama"],
                    "jumlah": row["jumlah"],
                    "subtotal": row["subtotal"],
                })
        context["riwayat_transaksi_kasir"] = {
            "status": (
                "Riwayat transaksi milik kasir dari database."
                if recent_transactions
                else "Belum ada riwayat transaksi untuk akun kasir ini."
            ),
            "transaksi": list(recent_transactions.values())[:20],
        }
    pesan_pengguna = (
        "Berikut konteks operasional dari database:\n"
        f"{json.dumps(context, default=str, ensure_ascii=False)}\n\n"
        f"Pertanyaan kasir: {data.pertanyaan}"
    )
    permintaan = URLRequest(
        OLLAMA_URL,
        data=json.dumps(
            {
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": instruksi},
                    {"role": "user", "content": pesan_pengguna},
                ],
                "stream": False,
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(
            permintaan,
            timeout=OLLAMA_TIMEOUT_SECONDS,
        ) as respons:
            hasil = json.loads(respons.read().decode("utf-8"))
        pesan_ai = hasil.get("message") if isinstance(hasil, dict) else None
        jawaban = pesan_ai.get("content") if isinstance(pesan_ai, dict) else None
        if not isinstance(jawaban, str) or not jawaban.strip():
            raise HTTPException(
                status_code=502,
                detail="AI tidak memberikan jawaban yang valid.",
            )
        return {"pertanyaan": data.pertanyaan, "jawaban": jawaban}
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=502,
            detail="Ollama mengirim respons JSON yang tidak valid.",
        ) from error
    except HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama memberikan HTTP error: {error.code}",
        ) from error
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise HTTPException(
                status_code=504,
                detail="Waktu tunggu respons AI habis.",
            ) from error
        raise HTTPException(
            status_code=503,
            detail="Tidak dapat terhubung ke Ollama. Pastikan Ollama berjalan.",
        ) from error
    except TimeoutError as error:
        raise HTTPException(
            status_code=504,
            detail="Waktu tunggu respons AI habis.",
        ) from error


@app.post(
    "/assistant",
    dependencies=[Depends(require_csrf_token)],
)
def tanya_ai(
    data: PertanyaanAI,
    identity: AuthenticatedSession = Depends(get_authenticated_session),
):
    if identity.user.role == "cashier":
        return _tanya_ai_kasir(data, identity.user.user_id)

    pertanyaan_lower = re.sub(
        r"\bomset\b",
        "omzet",
        data.pertanyaan.lower()
    )
    meminta_angka = _ada_frasa(
        pertanyaan_lower,
        (
            "berapa",
            "berapa banyak",
            "seberapa",
            "jumlah",
            "total",
            "hitung",
        )
    )
    meminta_rata_rata_transaksi = _ada_frasa(
        pertanyaan_lower,
        (
            "rata-rata transaksi",
            "rata rata transaksi",
            "rata-rata nilai transaksi",
            "rata rata nilai transaksi",
            "nilai rata-rata transaksi",
            "nilai rata rata transaksi",
            "rata2 transaksi",
        )
    )
    periode_7_hari = _ada_frasa(
        pertanyaan_lower,
        (
            "7 hari",
            "tujuh hari",
            "seminggu",
            "satu minggu",
            "sepekan",
            "satu pekan",
        )
    )
    menyebut_omzet = _ada_frasa(pertanyaan_lower, ("omzet",))
    meminta_omzet = menyebut_omzet and (
        meminta_angka
        or _ada_frasa(pertanyaan_lower, ("nilai omzet",))
        or periode_7_hari
    )
    meminta_jumlah_transaksi = (
        _ada_frasa(pertanyaan_lower, ("transaksi",))
        and meminta_angka
        and not meminta_rata_rata_transaksi
    )
    meminta_jumlah_transaksi = meminta_jumlah_transaksi or _ada_frasa(
        pertanyaan_lower,
        ("jumlah transaksi", "total transaksi", "berapa transaksi")
    )
    if menyebut_omzet:
        meminta_jumlah_transaksi = _ada_frasa(
            pertanyaan_lower,
            (
                "jumlah transaksi",
                "jumlah seluruh transaksi",
                "jumlah keseluruhan transaksi",
                "total transaksi",
                "berapa transaksi",
                "berapa banyak transaksi",
                "hitung transaksi",
            )
        )
    meminta_produk_terlaris = _ada_frasa(
        pertanyaan_lower,
        (
            "terlaris",
            "paling laris",
            "paling banyak terjual",
            "terbanyak terjual",
        )
    )
    meminta_pendapatan_tertinggi = (
        _ada_frasa(pertanyaan_lower, ("produk", "barang", "item"))
        and _ada_frasa(
            pertanyaan_lower,
            (
                "pendapatan tertinggi",
                "pendapatan terbesar",
                "pendapatan paling tinggi",
                "omzet tertinggi",
                "omzet terbesar",
                "omzet paling tinggi",
            )
        )
    )
    meminta_metrik_pendapatan_produk = (
        _ada_frasa(pertanyaan_lower, ("omzet", "pendapatan"))
        and (
            _ada_frasa(pertanyaan_lower, ("produk", "barang", "item"))
            or _menyebut_produk_tertentu(pertanyaan_lower)
        )
    )
    meminta_stok = _ada_frasa(pertanyaan_lower, ("stok", "stoknya"))
    menyebut_penjualan = _ada_frasa(pertanyaan_lower, ("penjualan",))
    meminta_unit_terjual = _meminta_unit_terjual(pertanyaan_lower) or (
        meminta_stok
        and meminta_angka
        and _ada_frasa(pertanyaan_lower, ("penjualan tertinggi",))
    )
    pertanyaan_total_stok = (
        meminta_stok
        and any(
            kata in pertanyaan_lower
            for kata in (
                "jumlah seluruh",
                "total stok",
                "stok total",
                "semua produk",
                "seluruh produk",
            )
        )
    )
    pertanyaan_stok_terbanyak = (
        meminta_stok
        and any(
            kata in pertanyaan_lower
            for kata in (
                "paling banyak",
                "terbanyak",
                "stok tertinggi",
                "stok paling tinggi",
            )
        )
    )
    pertanyaan_stok_terendah = (
        meminta_stok
        and any(
            kata in pertanyaan_lower
            for kata in (
                "paling sedikit",
                "stok terendah",
                "stok paling rendah",
                "stok minimum",
            )
        )
    )
    meminta_stok_rendah = _ada_frasa(
        pertanyaan_lower,
        (
            "stok rendah",
            "stoknya rendah",
            "stok menipis",
            "hampir habis",
            "perlu ditambah stok",
            "perlu restok",
            "butuh restok",
        )
    )
    periode_lain = _ada_frasa(
        pertanyaan_lower,
        (
            "hari ini",
            "kemarin",
            "lusa",
            "bulan",
            "sebulan",
            "bulanan",
            "tahun",
            "setahun",
            "tahunan",
            "tanggal",
            "harian",
            "mingguan",
            "kuartal",
            "triwulan",
            "semester",
            "minggu ini",
            "minggu lalu",
            "minggu terakhir",
            "pekan ini",
            "pekan lalu",
            "pekan terakhir",
        )
    )
    periode_lain = periode_lain or (
        re.search(r"\b\d+\s+hari\b", pertanyaan_lower) is not None
        and not periode_7_hari
    )
    periode_lain = periode_lain or bool(
        re.search(r"\b(?:19|20)\d{2}\b", pertanyaan_lower)
    )
    meminta_penjelasan = _ada_frasa(
        pertanyaan_lower,
        (
            "jelaskan",
            "kenapa",
            "mengapa",
            "bagaimana",
            "analisis",
            "bandingkan",
            "tren",
            "rekomendasi",
            "saran",
            "jelasin",
            "terangkan",
            "uraikan",
            "pengertian",
            "definisi",
            "apa itu",
            "alasan",
            "interpretasi",
        )
    )
    indikator_filter = _ada_frasa(
        pertanyaan_lower,
        (
            "di atas",
            "lebih dari",
            "lebih besar",
            "melebihi",
            "minimal",
            "setidaknya",
            "di bawah",
            "kurang dari",
            "lebih kecil",
            "maksimal",
            "antara",
            "berdasarkan",
            "menurut",
            "per",
            "tiap",
            "setiap",
            "per produk",
            "per kategori",
            "per hari",
            "untuk produk",
            "pada produk",
            "dari produk",
            "transaksi produk",
            "tiap produk",
            "setiap produk",
            "masing-masing",
            "kategori",
            "kelompok",
            "tunai",
            "cash",
            "transfer",
            "kartu",
            "berhasil",
            "sukses",
            "gagal",
            "dibatalkan",
            "lunas",
            "kasir",
            "pelanggan",
            "metode pembayaran",
            "status",
        )
    ) or bool(
        re.search(r"(?:>=|<=|>|<|=)", pertanyaan_lower)
        or re.search(r"\btransaksi\b.*\bdengan\b", pertanyaan_lower)
        or re.search(r"\btransaksi\b.*\b(?:rp|idr)\s*\d", pertanyaan_lower)
        or re.search(
            r"\btransaksi\b.*\b(?:yang memenuhi|yang memiliki)\b",
            pertanyaan_lower
        )
    )

    daftar_metrik_diminta = [
        (nama, diminta)
        for nama, diminta in (
            ("omzet", meminta_omzet),
            ("jumlah transaksi", meminta_jumlah_transaksi),
            ("rata-rata transaksi", meminta_rata_rata_transaksi),
            ("stok", meminta_stok),
            ("unit terjual", meminta_unit_terjual),
        )
        if diminta
    ]
    kombinasi_metrik = frozenset(
        nama for nama, _ in daftar_metrik_diminta
    )
    pasangan_metrik_didukung = {
        frozenset(("omzet", "jumlah transaksi")),
        frozenset(("jumlah transaksi", "rata-rata transaksi")),
        frozenset(("omzet", "rata-rata transaksi")),
        frozenset(("omzet", "jumlah transaksi", "rata-rata transaksi")),
        frozenset(("stok", "unit terjual")),
    }
    if (
        len(kombinasi_metrik) > 1
        and kombinasi_metrik not in pasangan_metrik_didukung
    ):
        nama_metrik = ", ".join(
            nama for nama, _ in daftar_metrik_diminta
        )
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                f"Permintaan gabungan metrik {nama_metrik} belum didukung "
                "dalam satu jawaban. Untuk menghindari jawaban parsial, "
                "silakan tanyakan metrik tersebut secara terpisah."
            ),
        }

    if (
        meminta_metrik_pendapatan_produk
        and _menyebut_produk_tertentu(pertanyaan_lower)
    ):
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                "Perhitungan omzet atau pendapatan untuk produk tertentu "
                "belum didukung."
            ),
        }

    if (
        not meminta_penjelasan
        and meminta_stok
        and meminta_unit_terjual
        and _menyebut_produk_tertentu(pertanyaan_lower)
    ):
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                "Perhitungan stok dan unit terjual untuk produk tertentu "
                "belum didukung."
            ),
        }

    if (
        not meminta_penjelasan
        and meminta_unit_terjual
        and not meminta_stok
        and _menyebut_produk_tertentu(pertanyaan_lower)
    ):
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                "Perhitungan unit terjual untuk produk tertentu "
                "belum didukung."
            ),
        }

    if (
        menyebut_penjualan
        and meminta_angka
        and _menyebut_produk_tertentu(pertanyaan_lower)
    ):
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                "Perhitungan penjualan untuk produk tertentu "
                "belum didukung."
            ),
        }

    meminta_transaksi = _ada_frasa(
        pertanyaan_lower,
        ("transaksi",)
    )
    meminta_metrik = (
        menyebut_omzet
        or menyebut_penjualan
        or meminta_transaksi
        or meminta_stok
        or meminta_unit_terjual
        or meminta_produk_terlaris
        or meminta_pendapatan_tertinggi
    )
    cakupan_tidak_didukung = (
        periode_lain
        or indikator_filter
        or (
            periode_7_hari
            and (
                meminta_stok
                or meminta_produk_terlaris
                or meminta_pendapatan_tertinggi
            )
        )
    )
    if meminta_metrik and cakupan_tidak_didukung:
        if meminta_stok and meminta_produk_terlaris:
            jawaban_tidak_didukung = (
                "Penentuan stok produk terlaris untuk periode atau filter "
                "tersebut belum didukung."
            )
        elif meminta_stok and meminta_unit_terjual:
            jawaban_tidak_didukung = (
                "Pertanyaan gabungan stok dan unit terjual untuk periode "
                "atau filter tersebut belum didukung."
            )
        elif meminta_stok:
            jawaban_tidak_didukung = (
                "Perhitungan stok untuk periode atau filter tersebut "
                "belum didukung."
            )
        elif meminta_produk_terlaris:
            jawaban_tidak_didukung = (
                "Perhitungan produk terlaris untuk periode atau filter "
                "tersebut belum didukung."
            )
        elif meminta_pendapatan_tertinggi:
            jawaban_tidak_didukung = (
                "Perhitungan produk dengan pendapatan tertinggi untuk "
                "periode atau filter tersebut belum didukung."
            )
        else:
            nama_metrik = []
            if menyebut_omzet:
                nama_metrik.append("omzet")
            if meminta_transaksi:
                nama_metrik.append("jumlah transaksi")
            if meminta_rata_rata_transaksi:
                nama_metrik.append("rata-rata transaksi")
            if meminta_unit_terjual:
                nama_metrik.append("unit terjual")
            elif menyebut_penjualan:
                nama_metrik.append("penjualan")
            jawaban_tidak_didukung = (
                f"Perhitungan {' dan '.join(nama_metrik)} untuk periode "
                "atau filter tersebut belum didukung."
            )

        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": jawaban_tidak_didukung,
        }

    if (
        meminta_metrik_pendapatan_produk
        and not meminta_pendapatan_tertinggi
    ):
        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": (
                "Perhitungan omzet atau pendapatan untuk produk tertentu "
                "belum didukung."
            ),
        }

    cakupan_stok_tidak_didukung = periode_7_hari or periode_lain or indikator_filter
    if cakupan_stok_tidak_didukung and (
        pertanyaan_total_stok
        or pertanyaan_stok_terbanyak
        or pertanyaan_stok_terendah
        or (meminta_stok and meminta_produk_terlaris)
        or (meminta_stok and meminta_unit_terjual)
    ):
        if meminta_stok and meminta_unit_terjual:
            jawaban_tidak_didukung = (
                "Pertanyaan gabungan stok dan unit terjual untuk periode "
                "atau filter tersebut belum didukung."
            )
        elif meminta_stok and meminta_produk_terlaris:
            jawaban_tidak_didukung = (
                "Penentuan stok produk terlaris untuk periode atau filter "
                "tersebut belum didukung."
            )
        elif pertanyaan_total_stok:
            jawaban_tidak_didukung = (
                "Perhitungan total stok untuk periode atau filter tersebut "
                "belum didukung."
            )
        elif pertanyaan_stok_terbanyak:
            jawaban_tidak_didukung = (
                "Perhitungan stok terbanyak untuk periode atau filter "
                "tersebut belum didukung."
            )
        else:
            jawaban_tidak_didukung = (
                "Perhitungan stok terendah untuk periode atau filter "
                "tersebut belum didukung."
            )

        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": jawaban_tidak_didukung,
        }

    if not meminta_penjelasan or meminta_rata_rata_transaksi:
        if meminta_stok_rendah:
            produk_aktif = get_products() or []
            if not produk_aktif:
                jawaban = "Tidak ada produk aktif yang terdaftar."
            else:
                produk_stok_rendah = sorted(
                    (
                        produk for produk in produk_aktif
                        if int(produk.get("stok") or 0) <= 5
                    ),
                    key=lambda produk: (
                        int(produk.get("stok") or 0),
                        produk["nama"].casefold(),
                    ),
                )
                if produk_stok_rendah:
                    daftar_produk = "\n".join(
                        f"- {produk['nama']}: {int(produk.get('stok') or 0)} unit"
                        for produk in produk_stok_rendah
                    )
                    jawaban = (
                        "Produk aktif dengan stok rendah (5 unit atau "
                        f"kurang):\n{daftar_produk}"
                    )
                else:
                    jawaban = (
                        "Tidak ada produk aktif dengan stok rendah "
                        "(5 unit atau kurang)."
                    )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if meminta_stok and meminta_produk_terlaris:
            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Penentuan stok produk terlaris untuk periode atau "
                        "filter tersebut belum didukung."
                    ),
                }

            produk_terlaris, _ = _produk_terlaris(
                get_data_analisis_produk()
            )
            if not produk_terlaris:
                if meminta_unit_terjual:
                    jawaban = (
                        "Data penjualan produk tidak tersedia, sehingga "
                        "unit terjual dan stok produk terlaris belum dapat "
                        "ditentukan."
                    )
                else:
                    jawaban = (
                        "Belum ada data penjualan produk untuk menentukan "
                        "stok produk terlaris."
                    )
            else:
                stok_aktif = {
                    produk["id"]: produk
                    for produk in get_products()
                }
                daftar_stok = []
                for produk in produk_terlaris:
                    stok = stok_aktif.get(produk["produk_id"])
                    if stok is None:
                        detail_stok = "stok terkini tidak tersedia."
                    else:
                        detail_stok = f"stok terkini {stok['stok']} unit."

                    if meminta_unit_terjual:
                        daftar_stok.append(
                            f"- {produk['nama']}: "
                            f"{int(produk.get('total_terjual') or 0)} unit "
                            f"terjual sepanjang waktu; {detail_stok}"
                        )
                    elif stok is None:
                        daftar_stok.append(
                            f"- {produk['nama']}: {detail_stok}"
                        )
                    else:
                        daftar_stok.append(
                            f"- {produk['nama']}: {stok['stok']} unit."
                        )

                if meminta_unit_terjual:
                    jawaban = (
                        "Stok dan unit terjual produk terlaris:\n"
                        + "\n".join(daftar_stok)
                    )
                elif len(produk_terlaris) == 1:
                    jawaban = (
                        f"Stok terkini produk terlaris "
                        f"{produk_terlaris[0]['nama']}:\n"
                        f"{daftar_stok[0]}"
                    )
                else:
                    jawaban = (
                        "Stok terkini produk-produk terlaris yang seri:\n"
                        + "\n".join(daftar_stok)
                    )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if meminta_stok and meminta_unit_terjual:
            if _menyebut_produk_tertentu(pertanyaan_lower):
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan stok dan unit terjual untuk produk "
                        "tertentu belum didukung."
                    ),
                }

            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Pertanyaan gabungan stok dan unit terjual untuk "
                        "periode atau filter tersebut belum didukung."
                    ),
                }

            produk_aktif = get_products() or []
            analisis_produk = get_data_analisis_produk() or []
            jawaban = []

            if produk_aktif:
                total_stok = sum(
                    int(produk.get("stok") or 0)
                    for produk in produk_aktif
                )
                jawaban.append(
                    "Total stok produk aktif saat ini adalah "
                    f"{total_stok} unit."
                )
            else:
                jawaban.append("Data stok produk aktif tidak tersedia.")

            if analisis_produk:
                total_unit_terjual = sum(
                    int(produk.get("total_terjual") or 0)
                    for produk in analisis_produk
                )
                jawaban.append(
                    "Total unit terjual sepanjang waktu adalah "
                    f"{total_unit_terjual} unit."
                )
            else:
                jawaban.append("Data penjualan produk tidak tersedia.")

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": " ".join(jawaban),
            }

        if pertanyaan_total_stok:
            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan total stok untuk periode atau filter "
                        "tersebut belum didukung."
                    ),
                }

            produk_aktif = get_products() or []
            if not produk_aktif:
                jawaban = "Belum ada data produk aktif."
            else:
                total_stok = sum(
                    int(produk.get("stok") or 0)
                    for produk in produk_aktif
                )
                jawaban = (
                    "Jumlah seluruh stok dari semua produk aktif "
                    f"saat ini adalah {total_stok} unit."
                )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if pertanyaan_stok_terbanyak:
            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan stok terbanyak untuk periode atau "
                        "filter tersebut belum didukung."
                    ),
                }

            produk_aktif = get_products() or []
            if not produk_aktif:
                jawaban = "Belum ada data produk aktif."
            else:
                stok_maksimum = max(
                    int(produk.get("stok") or 0)
                    for produk in produk_aktif
                )
                produk_stok_terbanyak = [
                    produk
                    for produk in produk_aktif
                    if int(produk.get("stok") or 0) == stok_maksimum
                ]
                daftar_produk = "\n".join(
                    f"- {produk['nama']}: {produk['stok']} unit"
                    for produk in produk_stok_terbanyak
                )
                jawaban = (
                    "Produk dengan stok paling banyak saat ini "
                    f"memiliki {stok_maksimum} unit:\n{daftar_produk}"
                )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if pertanyaan_stok_terendah:
            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan stok terendah untuk periode atau "
                        "filter tersebut belum didukung."
                    ),
                }

            produk_aktif = get_products() or []
            if not produk_aktif:
                jawaban = "Belum ada data produk aktif."
            else:
                produk_stok_terendah = sorted(
                    produk_aktif,
                    key=lambda produk: (
                        int(produk.get("stok") or 0),
                        produk["nama"].casefold(),
                    )
                )[:3]
                daftar_produk = "\n".join(
                    f"- {produk['nama']}: {produk['stok']} unit"
                    for produk in produk_stok_terendah
                )
                jawaban = (
                    "Tiga produk dengan stok paling sedikit saat ini:\n"
                    f"{daftar_produk}"
                )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if meminta_pendapatan_tertinggi and not meminta_stok:
            filter_pendapatan = _ada_frasa(
                pertanyaan_lower,
                (
                    "di atas",
                    "lebih dari",
                    "lebih besar",
                    "melebihi",
                    "di bawah",
                    "kurang dari",
                    "lebih kecil",
                    "antara",
                    "berdasarkan",
                    "per produk",
                    "per kategori",
                    "kategori",
                    "kelompok",
                )
            ) or bool(re.search(r"(?:>=|<=|>|<|=)", pertanyaan_lower))

            if periode_7_hari or periode_lain or filter_pendapatan:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan produk dengan pendapatan tertinggi "
                        "untuk periode atau filter tersebut belum didukung."
                    ),
                }

            produk_tertinggi, pendapatan_tertinggi = (
                _produk_pendapatan_tertinggi(get_data_analisis_produk())
            )
            if not produk_tertinggi:
                jawaban = (
                    "Belum ada data penjualan, sehingga produk dengan "
                    "pendapatan tertinggi belum dapat ditentukan."
                )
            else:
                pendapatan_format = (
                    f"Rp{int(pendapatan_tertinggi):,}".replace(",", ".")
                )
                if len(produk_tertinggi) == 1:
                    jawaban = (
                        "Produk dengan pendapatan tertinggi sepanjang waktu "
                        f"adalah {produk_tertinggi[0]['nama']} dengan total "
                        f"pendapatan {pendapatan_format}."
                    )
                else:
                    daftar_produk = "\n".join(
                        f"- {produk['nama']}"
                        for produk in produk_tertinggi
                    )
                    jawaban = (
                        "Produk dengan pendapatan tertinggi sepanjang waktu "
                        f"seri dengan total pendapatan {pendapatan_format}:\n"
                        f"{daftar_produk}"
                    )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if (
            meminta_omzet
            or meminta_jumlah_transaksi
            or meminta_rata_rata_transaksi
        ):
            metrik = []
            if meminta_omzet:
                metrik.append("omzet")
            if meminta_jumlah_transaksi:
                metrik.append("jumlah transaksi")
            if meminta_rata_rata_transaksi:
                metrik.append("rata-rata transaksi")
            nama_metrik = " dan ".join(metrik)

            if indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        f"Perhitungan {nama_metrik} dengan filter atau "
                        "pengelompokan tersebut belum didukung."
                    ),
                }

            if periode_lain:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        f"Perhitungan {nama_metrik} untuk periode yang "
                        "diminta belum didukung."
                    ),
                }

            if periode_7_hari:
                ringkasan_metrik = (
                    get_ringkasan_omzet_7_hari() or {}
                )
                cakupan_metrik = "dalam 7 hari terakhir"
            else:
                ringkasan_metrik = get_ringkasan_penjualan() or {}
                cakupan_metrik = "sepanjang waktu"

            jumlah_raw = ringkasan_metrik.get("jumlah_transaksi")
            omzet_raw = ringkasan_metrik.get("total_omzet")
            rata_rata_raw = ringkasan_metrik.get("rata_rata_transaksi")
            jumlah_tersedia = jumlah_raw is not None
            omzet_tersedia = omzet_raw is not None

            jawaban = []
            jumlah_transaksi = (
                int(jumlah_raw) if jumlah_tersedia else None
            )
            total_omzet = int(omzet_raw) if omzet_tersedia else None

            if jumlah_transaksi == 0:
                if periode_7_hari:
                    jawaban.append(
                        "Belum ada transaksi dalam 7 hari terakhir."
                    )
                else:
                    jawaban.append("Belum ada transaksi sepanjang waktu.")

            if meminta_omzet:
                if omzet_tersedia:
                    omzet_format = f"Rp{total_omzet:,}".replace(",", ".")
                    jawaban.append(
                        f"Total omzet {cakupan_metrik} adalah "
                        f"{omzet_format}."
                    )
                else:
                    jawaban.append(
                        f"Data omzet {cakupan_metrik} tidak tersedia."
                    )

            tampilkan_jumlah_transaksi = (
                meminta_jumlah_transaksi
                or (periode_7_hari and meminta_omzet)
            )
            if tampilkan_jumlah_transaksi:
                if jumlah_tersedia:
                    jawaban.append(
                        f"Jumlah transaksi {cakupan_metrik} adalah "
                        f"{jumlah_transaksi}."
                    )
                else:
                    jawaban.append(
                        f"Data jumlah transaksi {cakupan_metrik} "
                        "tidak tersedia."
                    )

            if meminta_rata_rata_transaksi:
                if jumlah_transaksi is None:
                    jawaban.append(
                        "Data jumlah transaksi tidak tersedia, sehingga "
                        f"rata-rata {cakupan_metrik} belum dapat dihitung."
                    )
                elif jumlah_transaksi == 0:
                    jawaban.append(
                        "Rata-rata nilai transaksi tidak dapat dihitung "
                        f"{cakupan_metrik} karena belum ada transaksi."
                    )
                elif rata_rata_raw is not None:
                    rata_rata_format = (
                        f"{float(rata_rata_raw):,.2f}"
                        .replace(",", "_")
                        .replace(".", ",")
                        .replace("_", ".")
                    )
                    jawaban.append(
                        "Rata-rata nilai transaksi "
                        f"{cakupan_metrik} adalah Rp{rata_rata_format}."
                    )
                else:
                    jawaban.append(
                        "Data rata-rata nilai transaksi "
                        f"{cakupan_metrik} tidak tersedia."
                    )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": " ".join(jawaban),
            }

        if meminta_produk_terlaris:
            if periode_7_hari or periode_lain or indikator_filter:
                return {
                    "pertanyaan": data.pertanyaan,
                    "jawaban": (
                        "Perhitungan produk terlaris untuk periode atau "
                        "filter tersebut belum didukung."
                    ),
                }

            produk_terlaris, jumlah_tertinggi = _produk_terlaris(
                get_data_analisis_produk()
            )
            if not produk_terlaris:
                jawaban = (
                    "Belum ada data penjualan produk, sehingga produk "
                    "terlaris belum dapat ditentukan."
                )
            elif len(produk_terlaris) == 1:
                jawaban = (
                    f"Produk terlaris sepanjang waktu adalah "
                    f"{produk_terlaris[0]['nama']} dengan "
                    f"{jumlah_tertinggi} unit terjual."
                )
            else:
                daftar_produk = "\n".join(
                    f"- {produk['nama']}" for produk in produk_terlaris
                )
                jawaban = (
                    f"Produk terlaris sepanjang waktu seri dengan "
                    f"{jumlah_tertinggi} unit terjual:\n{daftar_produk}"
                )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

        if meminta_unit_terjual:
            analisis_produk = get_data_analisis_produk() or []
            if not analisis_produk:
                jawaban = "Data penjualan produk tidak tersedia."
            else:
                total_unit_terjual = sum(
                    int(produk.get("total_terjual") or 0)
                    for produk in analisis_produk
                )
                jawaban = (
                    "Total unit terjual sepanjang waktu adalah "
                    f"{total_unit_terjual} unit."
                )

            return {
                "pertanyaan": data.pertanyaan,
                "jawaban": jawaban,
            }

    ringkasan = get_ringkasan_penjualan()
    rentang_7_hari = get_rentang_penjualan_hari(7)
    omzet_7_hari = get_ringkasan_omzet_7_hari(rentang_7_hari)
    analisis_produk = get_data_analisis_produk() or []
    penjualan_7_hari = get_data_penjualan_produk(
        7,
        rentang_7_hari,
        termasuk_nonaktif=True
    )
    stok_produk = get_products()
    omzet_harian = get_omzet_harian()
    jumlah_transaksi_7_hari_raw = (
        omzet_7_hari.get("jumlah_transaksi")
        if omzet_7_hari is not None
        else None
    )
    total_omzet_7_hari_raw = (
        omzet_7_hari.get("total_omzet")
        if omzet_7_hari is not None
        else None
    )
    jumlah_transaksi_7_hari = (
        int(jumlah_transaksi_7_hari_raw)
        if jumlah_transaksi_7_hari_raw is not None
        else None
    )
    total_omzet_7_hari = (
        int(total_omzet_7_hari_raw)
        if total_omzet_7_hari_raw is not None
        else None
    )
    if jumlah_transaksi_7_hari is None:
        status_jumlah_transaksi_7_hari = (
            "Data jumlah transaksi dalam 7 hari terakhir tidak tersedia."
        )
    elif jumlah_transaksi_7_hari == 0:
        status_jumlah_transaksi_7_hari = (
            "Tidak ada transaksi dalam 7 hari terakhir."
        )
    else:
        status_jumlah_transaksi_7_hari = (
            f"Ada {jumlah_transaksi_7_hari} transaksi dalam 7 hari terakhir."
        )
    status_omzet_7_hari = (
        "Data omzet dalam 7 hari terakhir tidak tersedia."
        if total_omzet_7_hari is None
        else "Data omzet dalam 7 hari terakhir tersedia."
    )

    total_unit_terjual = [
        {
            "nama_produk": produk["nama"],
            "total_terjual": int(produk["total_terjual"])
        }
        for produk in analisis_produk
    ]

    daftar_produk_terlaris, _ = _produk_terlaris(analisis_produk)
    produk_terlaris = [
        {
            "nama_produk": produk["nama"],
            "total_terjual": int(produk.get("total_terjual") or 0)
        }
        for produk in daftar_produk_terlaris
    ]

    daftar_produk_pendapatan_tertinggi, _ = (
        _produk_pendapatan_tertinggi(analisis_produk)
    )
    produk_pendapatan_tertinggi = [
        {
            "nama_produk": produk["nama"],
            "total_pendapatan": produk.get("total_pendapatan") or 0
        }
        for produk in daftar_produk_pendapatan_tertinggi
    ]

    ada_penjualan_7_hari = any(
        produk["total_terjual"] > 0
        for produk in penjualan_7_hari
    )

    stok_produk_saat_ini = [
        {
            "nama_produk": produk["nama"],
            "stok_saat_ini": produk["stok"]
        }
        for produk in stok_produk
    ]

    produk_stok_terendah = sorted(
        stok_produk,
        key=lambda produk: (
            int(produk["stok"]),
            produk["nama"].lower()
        )
    )[:3]

    produk_stok_rendah = sorted(
        (
            produk for produk in stok_produk
            if int(produk.get("stok") or 0) <= 5
        ),
        key=lambda produk: (
            int(produk.get("stok") or 0),
            produk["nama"].casefold(),
        ),
    )

    stok_maksimum = max(
        (int(produk["stok"]) for produk in stok_produk),
        default=0
    )

    produk_stok_terbanyak = [
        produk
        for produk in stok_produk
        if int(produk["stok"]) == stok_maksimum
    ]

    penjualan_produk_7_hari = [
        {
            "nama_produk": produk["nama"],
            "total_unit_terjual_7_hari": int(produk["total_terjual"])
        }
        for produk in penjualan_7_hari
    ]

    konteks_ml = {}
    if "prediksi" in data.pertanyaan.lower():
        from machine_learning.prediksi_produk import prediksi_semua_produk

        hasil_prediksi = prediksi_semua_produk()
        konteks_ml["prediksi_moving_average"] = {
            "hasil": hasil_prediksi,
            "status": (
                "Prediksi tersedia dari minimal tiga hari data per produk."
                if hasil_prediksi
                else "Data penjualan belum cukup untuk prediksi."
            ),
        }
    if "rekomendasi" in data.pertanyaan.lower():
        from machine_learning.rekomendasi_produk import (
            analisis_semua_rekomendasi,
        )

        konteks_ml["rekomendasi_apriori"] = (
            analisis_semua_rekomendasi()
        )

    if ada_penjualan_7_hari:
        status_penjualan_7_hari = (
            "Ada penjualan dalam 7 hari terakhir."
        )
    else:
        status_penjualan_7_hari = (
            "Tidak ada penjualan dalam 7 hari terakhir."
        )

    konteks = {
        "ringkasan_penjualan_sepanjang_waktu": ringkasan,
        "waktu_acuan_database": (
            rentang_7_hari[1] if rentang_7_hari else None
        ),
        "rentang_data_7_hari": {
            "mulai_inklusif": (
                rentang_7_hari[0] if rentang_7_hari else None
            ),
            "akhir_eksklusif": (
                rentang_7_hari[1] if rentang_7_hari else None
            ),
            "zona_waktu": "waktu database",
        },
        "ringkasan_omzet_7_hari_terakhir": {
            "periode": "7 hari terakhir",
            "jumlah_transaksi": jumlah_transaksi_7_hari,
            "status_jumlah_transaksi": status_jumlah_transaksi_7_hari,
            "total_omzet": total_omzet_7_hari,
            "status_total_omzet": status_omzet_7_hari,
            "status": status_jumlah_transaksi_7_hari,
        },
        "TOTAL UNIT TERJUAL": total_unit_terjual,
        "produk_terlaris_sepanjang_waktu": produk_terlaris,
        "produk_pendapatan_tertinggi_sepanjang_waktu": (
            produk_pendapatan_tertinggi
        ),
        "STOK PRODUK SAAT INI (BUKAN TOTAL PENJUALAN)": (
            stok_produk_saat_ini
        ),
        "batas_stok_rendah_unit": 5,
        "produk_stok_rendah": [
            {
                "nama_produk": produk["nama"],
                "stok_saat_ini": int(produk.get("stok") or 0),
            }
            for produk in produk_stok_rendah
        ],
        "penjualan_7_hari_terakhir": penjualan_produk_7_hari,
        "status_penjualan_7_hari": status_penjualan_7_hari,
        "omzet_harian": omzet_harian,
        **konteks_ml,
    }

    instruksi = """
    Kamu adalah asisten AI untuk aplikasi kasir.

    Jawab semua pertanyaan menggunakan bahasa Indonesia.

    ATURAN PENTING:
    1. Gunakan hanya informasi dari data yang diberikan.
    2. Jangan mengarang angka, nama produk, atau informasi penjualan.
    2a. Riwayat percakapan hanya untuk memahami rujukan pertanyaan.
        Gunakan snapshot database pada pesan terbaru sebagai sumber fakta;
        jangan memakai angka atau klaim dari jawaban lama jika berbeda.
    3. Untuk pertanyaan produk paling laris atau paling banyak terjual,
       gunakan produk_terlaris_sepanjang_waktu, berupa daftar semua produk
       dengan unit terjual tertinggi positif. Setiap item memiliki field
       nama_produk dan total_terjual; urutannya alfabetis dan semua produk
       yang seri harus disebutkan. TOTAL UNIT TERJUAL adalah daftar terpisah
       jumlah unit terjual setiap produk untuk seluruh transaksi.
    4. Jangan menggunakan informasi stok untuk menjawab jumlah unit terjual.
       STOK PRODUK SAAT INI adalah persediaan saat ini, bukan riwayat penjualan.
    5. Untuk pertanyaan tentang stok paling sedikit atau stok terendah,
        gunakan hanya STOK PRODUK SAAT INI.
        Urutkan berdasarkan stok_saat_ini dari nilai terkecil ke terbesar.
        Jika diminta 3 produk, tampilkan tepat 3 produk dengan stok terendah.
        Jangan menggunakan data penjualan untuk menentukan urutan stok.
    5a. Stok rendah selalu berarti stok saat ini <= 5 unit. Gunakan hanya
        produk_stok_rendah dan batas_stok_rendah_unit. Jangan menyebut
        produk dengan stok 10 atau 18 sebagai stok rendah.
    6. penjualan_7_hari_terakhir hanya berlaku untuk periode tujuh hari,
       dan bukan total penjualan sepanjang waktu.
    7. Jangan menukar jumlah produk terjual dengan pendapatan.
    8. Pendapatan produk menggunakan total_pendapatan.
    9. Produk dengan pendapatan terbesar ditentukan berdasarkan
        total pendapatan, bukan jumlah unit terjual.
    10. Untuk pertanyaan tentang pendapatan terbesar, gunakan
        produk_pendapatan_tertinggi_sepanjang_waktu, berupa daftar semua
        produk dengan total_pendapatan tertinggi positif. Setiap item
        memiliki field nama_produk dan total_pendapatan; urutannya alfabetis
        dan semua produk yang seri harus disebutkan.
    11. Jika produk_terlaris_sepanjang_waktu kosong, tidak ada produk dengan unit
        terjual positif; jangan menyatakan produk sebagai produk terlaris.
    12. Jika produk_pendapatan_tertinggi_sepanjang_waktu berupa daftar
        kosong, tidak ada produk dengan pendapatan positif; jangan
        menyatakan produk sebagai pemenang pendapatan.
    13. Bedakan data sepanjang waktu dengan data 7 hari terakhir.
    14. ringkasan_penjualan_sepanjang_waktu adalah agregat seluruh waktu.
        ringkasan_omzet_7_hari_terakhir hanya untuk 7 hari terakhir dan
        memuat jumlah transaksi serta total omzet pada periode tersebut.
        rentang_data_7_hari memakai waktu_acuan_database sebagai batas
        akhir eksklusif; awal rentang inklusif adalah tujuh hari sebelumnya.
        omzet_harian adalah ringkasan per hari, bukan agregat sepanjang
        waktu atau pengganti ringkasan 7 hari.
    15. Untuk ringkasan_omzet_7_hari_terakhir, nilai jumlah_transaksi 0
        berarti memang tidak ada transaksi. Nilai null atau field yang
        tidak tersedia berarti data jumlah transaksi tidak tersedia,
        bukan nol.
    16. Nilai total_omzet 0 adalah omzet nol yang tercatat. Nilai null
        atau field yang tidak tersedia berarti data omzet tidak tersedia,
        bukan Rp0. Jangan menyimpulkan ketersediaan omzet dari jumlah
        transaksi atau sebaliknya.
    17. Jika tidak ada penjualan dalam 7 hari terakhir,
        katakan bahwa tidak ada penjualan pada periode tersebut.
        Jangan membuat rekomendasi stok berdasarkan penjualan
        yang tidak tersedia.
        Ketiadaan transaksi 7 hari terakhir saja bukan bukti bisnis menurun;
        jangan menyimpulkan tren penurunan tanpa perbandingan historis.
    18. Jika informasi tidak tersedia, katakan bahwa data
        tidak tersedia.
    19. Jangan mengubah angka yang terdapat dalam data.
    20. Berikan jawaban yang jelas, singkat, dan mudah dipahami.
    21. Jika prediksi_moving_average atau rekomendasi_apriori tidak tersedia,
        jelaskan statusnya dan jangan mengarang hasil.
    22. Untuk aturan Apriori, gunakan antecedent, consequent, support,
        confidence, dan lift persis dari data yang diberikan.
    """

    pesan_pengguna = (
        f"Berikut data penjualan dari database:\n"
        f"{json.dumps(konteks, default=str, ensure_ascii=False)}\n\n"
        f"Pertanyaan pengguna: {data.pertanyaan}"
    )

    payload = {
        "model": OLLAMA_MODEL,
        "messages": (
            [{"role": "system", "content": instruksi}]
            + [
                {"role": pesan.role, "content": pesan.content}
                for pesan in data.riwayat
            ]
            + [{"role": "user", "content": pesan_pengguna}]
        ),
        "stream": False
    }

    permintaan = URLRequest(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(
            permintaan,
            timeout=OLLAMA_TIMEOUT_SECONDS,
        ) as respons:
            hasil = json.loads(
                respons.read().decode("utf-8")
            )

        if not isinstance(hasil, dict):
            raise HTTPException(
                status_code=502,
                detail="Format respons dari Ollama tidak valid."
            )

        pesan_ai = hasil.get("message")

        if not isinstance(pesan_ai, dict):
            raise HTTPException(
                status_code=502,
                detail="Format respons dari Ollama tidak valid."
            )

        jawaban = pesan_ai.get("content")

        if not isinstance(jawaban, str) or not jawaban.strip():
            raise HTTPException(
                status_code=502,
                detail="AI tidak memberikan jawaban."
            )

        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": jawaban
        }

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=502,
            detail="Ollama mengirim respons JSON yang tidak valid."
        )

    except HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama memberikan HTTP error: {error.code}"
        )

    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise HTTPException(
                status_code=504,
                detail="Waktu tunggu respons AI habis."
            ) from error
        raise HTTPException(
            status_code=503,
            detail="Tidak dapat terhubung ke Ollama. Pastikan Ollama berjalan."
        )

    except TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Waktu tunggu respons AI habis."
        )
