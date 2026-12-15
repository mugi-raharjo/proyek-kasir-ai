const API_URL = "http://127.0.0.1:8000/produk";
const AUTH_URL = "http://127.0.0.1:8000/auth";
const ADMIN_STATUS_URL = "http://127.0.0.1:8000/admin/status";
const CSRF_STORAGE_KEY = "kasir_auth_csrf";
const AI_REQUEST_TIMEOUT_MS = 65000;

let keranjang = [];
let semuaProduk = [];
let adminMutasiDiizinkan = false;
let csrfTokenAdmin = "";
let roleLoginDipilih = "";
let roleAktif = "";
let idPenggunaAktif = null;
const grafikAdmin = new Map();

const loginApp = document.getElementById("login-app");
const pilihanRoleLogin = document.getElementById("pilihan-role-login");
const judulFormLogin = document.getElementById("judul-form-login");
const statusLogin = document.getElementById("status-login");
const tombolKembaliLogin = document.getElementById("tombol-kembali-login");
const aplikasiTerautentikasi = document.getElementById(
    "aplikasi-terautentikasi"
);
const headerAplikasi = document.getElementById("beranda");
const labelRoleAktif = document.getElementById("label-role-aktif");
const tampilanBerdasarkanRole = document.querySelectorAll("[data-role-view]");
const panelKasir = document.querySelectorAll("[data-kasir-panel]");
const navigasiKasir = document.querySelector(
    ".dashboard-kasir-header nav"
);
const jumlahProdukKasir = document.getElementById("jumlah-produk-kasir");
const jumlahProdukHabisKasir = document.getElementById(
    "jumlah-produk-habis-kasir"
);
const daftarRiwayatKasir = document.getElementById("daftar-riwayat-kasir");
const statusRiwayatKasir = document.getElementById("status-riwayat-kasir");
const tombolRefreshRiwayatKasir = document.getElementById(
    "tombol-refresh-riwayat-kasir"
);
const daftarRiwayatAdmin = document.getElementById("daftar-riwayat-admin");
const statusRiwayatAdmin = document.getElementById("status-riwayat-admin");
const ringkasanRiwayatAdmin = document.getElementById(
    "ringkasan-riwayat-admin"
);
const tombolRefreshRiwayatAdmin = document.getElementById(
    "tombol-refresh-riwayat-admin"
);
const detailTransaksiAdmin = document.getElementById(
    "detail-transaksi-admin"
);
const formAiAssistantAdmin = document.getElementById(
    "form-ai-assistant-admin"
);
const inputPertanyaanAiAdmin = document.getElementById(
    "pertanyaan-ai-admin"
);
const tombolKirimAiAdmin = document.getElementById(
    "tombol-kirim-ai-admin"
);
const statusAiAdmin = document.getElementById("status-ai-admin");
const riwayatAiAdmin = document.getElementById("riwayat-ai-admin");
const statusAnalisisAdmin = document.getElementById("status-analisis-admin");
const perbandinganAnalisisAdmin = document.getElementById(
    "perbandingan-analisis-admin"
);
const omzetAdmin = document.getElementById("omzet-admin");
const transaksiAdmin = document.getElementById("transaksi-admin");
const analisisProdukAdmin = document.getElementById("analisis-produk-admin");
const analisisHarianAdmin = document.getElementById("analisis-harian-admin");
const tombolMuatAnalisisAdmin = document.getElementById(
    "tombol-muat-analisis-admin"
);
const statusPrediksiAdmin = document.getElementById("status-prediksi-admin");
const periodePrediksiAdmin = document.getElementById(
    "periode-prediksi-admin"
);
const hasilPrediksiAdmin = document.getElementById("hasil-prediksi-admin");
const tombolMuatPrediksiAdmin = document.getElementById(
    "tombol-muat-prediksi-admin"
);
const formRekomendasiAdmin = document.getElementById(
    "form-rekomendasi-admin"
);
const inputNamaProdukRekomendasiAdmin = document.getElementById(
    "nama-produk-rekomendasi-admin"
);
const tombolRekomendasiAdmin = document.getElementById(
    "tombol-rekomendasi-admin"
);
const statusRekomendasiAdmin = document.getElementById(
    "status-rekomendasi-admin"
);
const hasilRekomendasiAdmin = document.getElementById(
    "hasil-rekomendasi-admin"
);
const tombolCheckout = document.getElementById("tombol-checkout");
const inputUangDibayar = document.getElementById("uang-dibayar");
const hasilTransaksi = document.getElementById("hasil-transaksi");
const daftarProduk = document.getElementById("daftar-produk");
const inputPencarianProduk = document.getElementById("pencarian-produk");
const formAiAssistant = document.getElementById("form-ai-assistant");
const inputPertanyaanAi = document.getElementById("pertanyaan-ai");
const tombolKirimAi = document.getElementById("tombol-kirim-ai");
const riwayatAi = document.getElementById("riwayat-ai");
const statusAi = document.getElementById("status-ai");
const statusKoneksiAi = document.getElementById("status-koneksi-ai");
const indikatorKoneksiAi = document.getElementById("indikator-koneksi-ai");
const chipSaranAi = document.querySelectorAll(".chip-saran-ai");
const navigasiAdmin = document.getElementById("navigasi-admin");
const panelAdmin = document.querySelectorAll("[data-admin-panel]");
const dashboardAdmin = document.getElementById("dashboard-admin");
const judulHalamanAdmin = document.getElementById("judul-halaman-admin");
const tombolSidebarAdmin = document.getElementById("tombol-sidebar-admin");
const overlaySidebarAdmin = document.getElementById("overlay-sidebar-admin");
const formLoginAdmin = document.getElementById("form-login-admin");
const inputEmailLoginAdmin = document.getElementById("email-login-admin");
const inputPasswordLoginAdmin = document.getElementById("password-login-admin");
const tombolLoginAdmin = document.getElementById("tombol-login-admin");
const tombolLogoutAdmin = document.getElementById("tombol-logout-admin");
const tombolLogoutKasir = document.getElementById("tombol-logout-kasir");
const inputPencarianProdukAdmin = document.getElementById(
    "pencarian-produk-admin"
);
const daftarProdukAdmin = document.getElementById("daftar-produk-admin");
const jumlahProdukAdmin = document.getElementById("jumlah-produk-admin");
const jumlahStokRendahAdmin = document.getElementById(
    "jumlah-stok-rendah-admin"
);
const jumlahProdukStokAdmin = document.getElementById(
    "jumlah-produk-stok-admin"
);
const jumlahStokRendahStokAdmin = document.getElementById(
    "jumlah-stok-rendah-stok-admin"
);
const jumlahStokHabisAdmin = document.getElementById(
    "jumlah-stok-habis-admin"
);
const jumlahPersediaanStokAdmin = document.getElementById(
    "jumlah-persediaan-stok-admin"
);
const daftarStokAdmin = document.getElementById("daftar-stok-admin");
const statusAdminProduk = document.getElementById("status-admin-produk");
const statusAdminStok = document.getElementById("status-admin-stok");
const formProdukAdmin = document.getElementById("form-produk-admin");
const idProdukEditAdmin = document.getElementById("id-produk-edit-admin");
const judulFormProdukAdmin = document.getElementById(
    "judul-form-produk-admin"
);
const inputNamaProdukAdmin = document.getElementById("nama-produk-admin");
const inputHargaProdukAdmin = document.getElementById("harga-produk-admin");
const inputStokAwalAdmin = document.getElementById("stok-awal-produk-admin");
const tombolSimpanProdukAdmin = document.getElementById(
    "simpan-produk-admin"
);
const tombolBatalEditProdukAdmin = document.getElementById(
    "batal-edit-produk-admin"
);
const formProdukAdminFieldset = formProdukAdmin.querySelector("fieldset");
const formStokAdmin = document.getElementById("form-stok-admin");
const formStokAdminFieldset = formStokAdmin.querySelector("fieldset");
const pilihanProdukStokAdmin = document.getElementById(
    "produk-pilihan-stok-admin"
);
const inputJumlahPerubahanStokAdmin = document.getElementById(
    "jumlah-perubahan-stok-admin"
);
const jumlahTransaksiDashboardAdmin = document.getElementById(
    "jumlah-transaksi-dashboard-admin"
);
const omzetDashboardAdmin = document.getElementById("omzet-dashboard-admin");
const rataTransaksiDashboardAdmin = document.getElementById(
    "rata-transaksi-dashboard-admin"
);
const statusDashboardAdmin = document.getElementById("status-dashboard-admin");
const koneksiDatabaseAdmin = document.getElementById(
    "koneksi-database-admin"
);
const namaDatabaseAdmin = document.getElementById("nama-database-admin");
const jumlahProdukStatusAdmin = document.getElementById(
    "jumlah-produk-status-admin"
);
const jumlahTransaksiStatusAdmin = document.getElementById(
    "jumlah-transaksi-status-admin"
);
const transaksiTerakhirStatusAdmin = document.getElementById(
    "transaksi-terakhir-status-admin"
);
const tabelAutentikasiAdmin = document.getElementById(
    "tabel-autentikasi-admin"
);
const pesanStatusDatabaseAdmin = document.getElementById(
    "pesan-status-database-admin"
);
const produkStokTerendahAdmin = document.getElementById(
    "produk-stok-terendah-admin"
);
const produkStokTertinggiAdmin = document.getElementById(
    "produk-stok-tertinggi-admin"
);
const aktivitasTerbaruAdmin = document.getElementById(
    "aktivitas-terbaru-admin"
);
const rataRataAdmin = document.getElementById("rata-rata-admin");
const unitTerjualAdmin = document.getElementById("unit-terjual-admin");
const filterTransaksiDariAdmin = document.getElementById(
    "filter-transaksi-dari-admin"
);
const filterTransaksiSampaiAdmin = document.getElementById(
    "filter-transaksi-sampai-admin"
);
const filterTransaksiCariAdmin = document.getElementById(
    "filter-transaksi-cari-admin"
);
const filterAnalisisDariAdmin = document.getElementById(
    "filter-analisis-dari-admin"
);
const filterAnalisisSampaiAdmin = document.getElementById(
    "filter-analisis-sampai-admin"
);
const formPenggunaAdmin = document.getElementById("form-pengguna-admin");
const formPenggunaAdminFieldset = formPenggunaAdmin.querySelector("fieldset");
const daftarPenggunaAdmin = document.getElementById("daftar-pengguna-admin");
const statusPenggunaAdmin = document.getElementById("status-pengguna-admin");
const pencarianPenggunaAdmin = document.getElementById(
    "pencarian-pengguna-admin"
);
const emailPenggunaAdmin = document.getElementById("email-pengguna-admin");
const passwordPenggunaAdmin = document.getElementById(
    "password-pengguna-admin"
);
const rolePenggunaAdmin = document.getElementById("role-pengguna-admin");
const tombolRefreshPenggunaAdmin = document.getElementById(
    "tombol-refresh-pengguna-admin"
);
const formKasirAdmin = document.getElementById("form-kasir-admin");
const formKasirAdminFieldset = formKasirAdmin.querySelector("fieldset");
const daftarKasirAdmin = document.getElementById("daftar-kasir-admin");
const statusKasirAdmin = document.getElementById("status-kasir-admin");
const pencarianKasirAdmin = document.getElementById("pencarian-kasir-admin");
const filterStatusKasirAdmin = document.getElementById(
    "filter-status-kasir-admin"
);
const tombolRefreshKasirAdmin = document.getElementById(
    "tombol-refresh-kasir-admin"
);
const namaKasirAdmin = document.getElementById("nama-kasir-admin");
const emailKasirAdmin = document.getElementById("email-kasir-admin");
const passwordKasirAdmin = document.getElementById("password-kasir-admin");
const konfirmasiPasswordKasirAdmin = document.getElementById(
    "konfirmasi-password-kasir-admin"
);

let aiSedangMemproses = false;
let aiAdminSedangMemproses = false;
let riwayatAiAdminContext = [];
const BATAS_STOK_RENDAH = 5;

function simpanTokenCsrfAdmin(token) {
    csrfTokenAdmin = token;
    try {
        sessionStorage.setItem(CSRF_STORAGE_KEY, token);
    } catch (error) {
        console.error("Token CSRF tidak dapat disimpan untuk sesi ini:", error);
    }
}

function hapusTokenCsrfAdmin() {
    csrfTokenAdmin = "";
    try {
        sessionStorage.removeItem(CSRF_STORAGE_KEY);
    } catch (error) {
        console.error("Token CSRF sesi tidak dapat dihapus:", error);
    }
}

try {
    csrfTokenAdmin = sessionStorage.getItem(CSRF_STORAGE_KEY) || "";
} catch (error) {
    console.error("Token CSRF sesi tidak dapat dipulihkan:", error);
}

function renderProduk() {
    const kataKunci = inputPencarianProduk.value
        .trim()
        .toLocaleLowerCase("id-ID");
    const produkCocok = semuaProduk.filter((produk) =>
        produk.nama.toLocaleLowerCase("id-ID").includes(kataKunci)
    );

    daftarProduk.replaceChildren();

    if (produkCocok.length === 0) {
        const pesan = document.createElement("p");
        pesan.textContent = kataKunci
            ? "Tidak ada produk yang cocok dengan pencarian."
            : "Belum ada produk yang tersedia.";
        daftarProduk.appendChild(pesan);
        return;
    }

    produkCocok.forEach((item) => {
        const kartu = document.createElement("article");
        kartu.className = "kartu-produk";

        const nama = document.createElement("h3");
        nama.textContent = item.nama;

        const harga = document.createElement("p");
        harga.textContent = `Rp ${item.harga.toLocaleString("id-ID")}`;

        const stok = document.createElement("p");
        stok.textContent = `Stok: ${item.stok}`;

        const tombol = document.createElement("button");
        tombol.type = "button";
        tombol.textContent = "Tambah ke Keranjang";
        tombol.addEventListener("click", () => tambahKeKeranjang(item));

        kartu.append(nama, harga, stok, tombol);
        daftarProduk.appendChild(kartu);
    });
}

async function tampilkanProduk() {
    try {
        const response = await fetch(API_URL, { credentials: "include" });

        if (!response.ok) {
            if (response.status === 401) {
                kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
                return;
            }
            throw new Error("Gagal mengambil data produk");
        }

        const produk = await response.json();

        if (!Array.isArray(produk)) {
            throw new Error("Format data produk tidak valid");
        }

        semuaProduk = produk;
        renderProduk();
        renderRingkasanAdmin();
        renderRingkasanKasir();
        renderProdukAdmin();
        renderPilihanProdukStokAdmin();
        return true;
    } catch (error) {
        daftarProduk.textContent = "Gagal memuat produk. Silakan coba lagi.";
        statusAdminProduk.textContent =
            "Katalog produk gagal dimuat; periksa koneksi lalu coba lagi.";
        if (daftarProdukAdmin) {
            daftarProdukAdmin.replaceChildren();
            const baris = document.createElement("tr");
            const pesan = document.createElement("td");
            pesan.colSpan = 5;
            pesan.textContent = "Katalog produk belum dapat dimuat.";
            baris.appendChild(pesan);
            daftarProdukAdmin.appendChild(baris);
        }
        console.error(error);
        return false;
    }
}

async function muatProdukAdmin() {
    statusAdminProduk.textContent = "Memuat seluruh produk…";
    try {
        const hasil = await kirimPermintaanAdmin(
            "http://127.0.0.1:8000/admin/produk",
            { method: "GET" }
        );
        if (!Array.isArray(hasil)) {
            throw new Error("Respons daftar produk tidak valid.");
        }
        semuaProduk = hasil;
        renderProdukAdmin();
        renderPilihanProdukStokAdmin();
        renderRingkasanStokAdmin();
        jumlahProdukAdmin.textContent = hasil.filter(
            (produk) => Boolean(produk.aktif)
        ).length.toLocaleString("id-ID");
        jumlahStokRendahAdmin.textContent = hasil.filter(
            (produk) =>
                Boolean(produk.aktif)
                && Number(produk.stok) <= BATAS_STOK_RENDAH
        ).length.toLocaleString("id-ID");
        statusAdminProduk.textContent = hasil.length
            ? ""
            : "Belum ada produk pada database.";
        return true;
    } catch (error) {
        statusAdminProduk.textContent = error.message;
        console.error("Gagal memuat seluruh produk admin:", error);
        return false;
    }
}

function renderRingkasanAdmin() {
    if (!jumlahProdukAdmin || !jumlahStokRendahAdmin) {
        return;
    }
    jumlahProdukAdmin.textContent = semuaProduk.length.toLocaleString("id-ID");
    jumlahStokRendahAdmin.textContent = semuaProduk
        .filter((produk) => Number(produk.stok) <= BATAS_STOK_RENDAH)
        .length
        .toLocaleString("id-ID");
}

function renderRingkasanKasir() {
    jumlahProdukKasir.textContent = semuaProduk.length.toLocaleString("id-ID");
    jumlahProdukHabisKasir.textContent = semuaProduk
        .filter((produk) => Number(produk.stok) === 0)
        .length
        .toLocaleString("id-ID");
}

function pilihPanelKasir(panelDipilih) {
    panelKasir.forEach((panel) => {
        panel.hidden = panel.dataset.kasirPanel !== panelDipilih;
    });
    document.querySelectorAll("[data-kasir-view]").forEach((tombol) => {
        if (tombol.dataset.kasirView === panelDipilih) {
            tombol.setAttribute("aria-current", "page");
        } else {
            tombol.removeAttribute("aria-current");
        }
    });
    if (panelDipilih === "history") {
        muatRiwayatKasir();
    }
}

function buatSelTabel(teks) {
    const sel = document.createElement("td");
    sel.textContent = teks;
    return sel;
}

function formatTanggalAdmin(nilai, hanyaTanggal = false) {
    if (!nilai) {
        return "—";
    }

    const teks = String(nilai);
    const cocok = teks.match(
        /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$/
    );
    const tanggal = cocok
        ? new Date(
            Number(cocok[1]),
            Number(cocok[2]) - 1,
            Number(cocok[3]),
            Number(cocok[4] || 0),
            Number(cocok[5] || 0),
            Number(cocok[6] || 0)
        )
        : new Date(teks);

    if (Number.isNaN(tanggal.getTime())) {
        return teks;
    }

    return new Intl.DateTimeFormat(
        "id-ID",
        hanyaTanggal
            ? { day: "2-digit", month: "short", year: "numeric" }
            : { dateStyle: "medium", timeStyle: "short" }
    ).format(tanggal);
}

function renderMarkdownInline(container, teks) {
    const pola = /(\*\*[^*\n]+\*\*|__[^_\n]+__|`[^`\n]+`|\*[^*\n]+\*|_[^_\n]+_)/g;
    let posisi = 0;
    let cocok = pola.exec(teks);

    while (cocok) {
        if (cocok.index > posisi) {
            container.appendChild(
                document.createTextNode(teks.slice(posisi, cocok.index))
            );
        }

        const token = cocok[0];
        let elemen;
        let isi;
        if (token.startsWith("**") || token.startsWith("__")) {
            elemen = document.createElement("strong");
            isi = token.slice(2, -2);
        } else if (token.startsWith("`")) {
            elemen = document.createElement("code");
            isi = token.slice(1, -1);
        } else {
            elemen = document.createElement("em");
            isi = token.slice(1, -1);
        }
        elemen.textContent = isi;
        container.appendChild(elemen);
        posisi = pola.lastIndex;
        cocok = pola.exec(teks);
    }

    if (posisi < teks.length) {
        container.appendChild(document.createTextNode(teks.slice(posisi)));
    }
}

function renderMarkdownAman(container, teks) {
    const baris = String(teks).replace(/\r\n?/g, "\n").split("\n");
    let paragraf = [];
    let daftarAktif = null;
    let jenisDaftarAktif = "";

    const tutupParagraf = () => {
        if (!paragraf.length) {
            return;
        }
        const elemen = document.createElement("p");
        renderMarkdownInline(elemen, paragraf.join("\n"));
        container.appendChild(elemen);
        paragraf = [];
    };

    const tutupDaftar = () => {
        daftarAktif = null;
        jenisDaftarAktif = "";
    };

    const ambilSelTabel = (barisTabel) =>
        barisTabel
            .trim()
            .replace(/^\|/, "")
            .replace(/\|$/, "")
            .split("|")
            .map((sel) => sel.trim());

    for (let indeks = 0; indeks < baris.length; indeks += 1) {
        const teksBaris = baris[indeks];
        const pagar = teksBaris.match(/^\s*(#{1,4})\s+(.+)$/);
        const kode = teksBaris.match(/^\s*```/);
        const daftar = teksBaris.match(/^\s*([-*+]|\d+\.)\s+(.+)$/);
        const selTabel = teksBaris.includes("|")
            ? ambilSelTabel(teksBaris)
            : [];
        const pemisahTabel = baris[indeks + 1]
            ? ambilSelTabel(baris[indeks + 1])
            : [];
        const adalahPemisahTabel =
            pemisahTabel.length > 1
            && pemisahTabel.every((sel) => /^:?-{3,}:?$/.test(sel));

        if (!teksBaris.trim()) {
            tutupParagraf();
            tutupDaftar();
            continue;
        }

        if (kode) {
            tutupParagraf();
            tutupDaftar();
            const isiKode = [];
            indeks += 1;
            while (indeks < baris.length && !/^\s*```/.test(baris[indeks])) {
                isiKode.push(baris[indeks]);
                indeks += 1;
            }
            const pre = document.createElement("pre");
            const code = document.createElement("code");
            code.textContent = isiKode.join("\n");
            pre.appendChild(code);
            container.appendChild(pre);
            continue;
        }

        if (pagar) {
            tutupParagraf();
            tutupDaftar();
            const heading = document.createElement(`h${pagar[1].length}`);
            renderMarkdownInline(heading, pagar[2]);
            container.appendChild(heading);
            continue;
        }

        if (selTabel.length > 1 && adalahPemisahTabel) {
            tutupParagraf();
            tutupDaftar();
            const tabel = document.createElement("table");
            const thead = document.createElement("thead");
            const barisHeader = document.createElement("tr");
            selTabel.forEach((isi) => {
                const th = document.createElement("th");
                renderMarkdownInline(th, isi);
                barisHeader.appendChild(th);
            });
            thead.appendChild(barisHeader);
            tabel.appendChild(thead);
            const tbody = document.createElement("tbody");
            indeks += 2;
            while (indeks < baris.length && baris[indeks].includes("|")) {
                const tr = document.createElement("tr");
                ambilSelTabel(baris[indeks]).forEach((isi) => {
                    const td = document.createElement("td");
                    renderMarkdownInline(td, isi);
                    tr.appendChild(td);
                });
                tbody.appendChild(tr);
                indeks += 1;
            }
            tabel.appendChild(tbody);
            container.appendChild(tabel);
            indeks -= 1;
            continue;
        }

        if (daftar) {
            tutupParagraf();
            const jenisDaftar = /^\d/.test(daftar[1]) ? "ol" : "ul";
            if (jenisDaftarAktif !== jenisDaftar) {
                tutupDaftar();
                daftarAktif = document.createElement(jenisDaftar);
                jenisDaftarAktif = jenisDaftar;
                container.appendChild(daftarAktif);
            }
            const item = document.createElement("li");
            renderMarkdownInline(item, daftar[2]);
            daftarAktif.appendChild(item);
            continue;
        }

        tutupDaftar();
        paragraf.push(teksBaris);
    }

    tutupParagraf();
}

async function muatRiwayatKasir() {
    statusRiwayatKasir.textContent = "Memuat riwayat transaksi…";
    try {
        const response = await fetch(
            "http://127.0.0.1:8000/transaksi/milik-saya",
            { credentials: "include" }
        );
        if (response.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return;
        }
        if (!response.ok) {
            throw new Error("Riwayat transaksi belum tersedia.");
        }
        const transaksi = await response.json();
        daftarRiwayatKasir.replaceChildren();
        if (!Array.isArray(transaksi) || transaksi.length === 0) {
            const barisKosong = document.createElement("tr");
            const selKosong = buatSelTabel("Belum ada transaksi.");
            selKosong.colSpan = 5;
            barisKosong.appendChild(selKosong);
            daftarRiwayatKasir.appendChild(barisKosong);
        } else {
            transaksi.forEach((item) => {
                const baris = document.createElement("tr");
                baris.append(
                    buatSelTabel(`#${item.id}`),
                    buatSelTabel(formatTanggalAdmin(item.tanggal)),
                    buatSelTabel(String(item.nama ?? "—")),
                    buatSelTabel(String(item.jumlah ?? "—")),
                    buatSelTabel(
                        `Rp ${Number(item.total).toLocaleString("id-ID")}`
                    )
                );
                daftarRiwayatKasir.appendChild(baris);
            });
        }
        statusRiwayatKasir.textContent = "";
    } catch (error) {
        statusRiwayatKasir.textContent =
            "Riwayat kasir gagal dimuat. Periksa sesi dan skema database.";
        console.error("Gagal memuat riwayat kasir:", error);
    }
}

async function muatRiwayatAdmin() {
    statusRiwayatAdmin.textContent = "Memuat riwayat transaksi…";
    try {
        const parameter = new URLSearchParams();
        if (filterTransaksiDariAdmin.value) {
            parameter.set("from_date", filterTransaksiDariAdmin.value);
        }
        if (filterTransaksiSampaiAdmin.value) {
            parameter.set("to_date", filterTransaksiSampaiAdmin.value);
        }
        if (filterTransaksiCariAdmin.value.trim()) {
            parameter.set("q", filterTransaksiCariAdmin.value.trim());
        }
        const query = parameter.toString();
        const suffix = query ? `?${query}` : "";
        const transaksi = await kirimPermintaanAdmin(
            `http://127.0.0.1:8000/transaksi${suffix}`,
            { method: "GET" }
        );
        daftarRiwayatAdmin.replaceChildren();
        if (!Array.isArray(transaksi) || transaksi.length === 0) {
            const barisKosong = document.createElement("tr");
            const selKosong = buatSelTabel("Belum ada transaksi.");
            selKosong.colSpan = 7;
            barisKosong.appendChild(selKosong);
            daftarRiwayatAdmin.appendChild(barisKosong);
        } else {
            const perTransaksi = new Map();
            transaksi.forEach((item) => {
                if (!perTransaksi.has(item.id)) {
                    perTransaksi.set(item.id, {
                        ...item,
                        namaProduk: [],
                        jumlahProduk: 0,
                    });
                }
                const grup = perTransaksi.get(item.id);
                if (item.nama) {
                    grup.namaProduk.push(item.nama);
                    grup.jumlahProduk += Number(item.jumlah || 0);
                }
            });
            const totalOmzet = Array.from(perTransaksi.values()).reduce(
                (total, item) => total + Number(item.total || 0),
                0
            );
            ringkasanRiwayatAdmin.textContent =
                `${perTransaksi.size.toLocaleString("id-ID")} transaksi · total omzet Rp ${totalOmzet.toLocaleString("id-ID")}`;
            perTransaksi.forEach((item) => {
                const baris = document.createElement("tr");
                const tombolDetail = document.createElement("button");
                tombolDetail.type = "button";
                tombolDetail.dataset.transaksiId = String(item.id);
                tombolDetail.textContent = "Detail";
                const selDetail = document.createElement("td");
                selDetail.appendChild(tombolDetail);
                baris.append(
                    buatSelTabel(`#${item.id}`),
                    buatSelTabel(formatTanggalAdmin(item.tanggal)),
                    buatSelTabel(item.namaProduk.join(", ") || "Tanpa item"),
                    buatSelTabel(String(item.jumlahProduk)),
                    buatSelTabel(
                        `Rp ${Number(item.total).toLocaleString("id-ID")}`
                    ),
                    buatSelTabel(
                        `Dibayar Rp ${Number(item.uang_diterima || 0).toLocaleString("id-ID")} · Kembali Rp ${Number(item.kembalian || 0).toLocaleString("id-ID")}`
                    ),
                    selDetail
                );
                daftarRiwayatAdmin.appendChild(baris);
            });
        }
        if (transaksi.length === 0) {
            ringkasanRiwayatAdmin.textContent =
                "0 transaksi · total omzet Rp 0";
        }
        statusRiwayatAdmin.textContent = "";
    } catch (error) {
        statusRiwayatAdmin.textContent =
            "Riwayat transaksi gagal dimuat. Periksa koneksi backend.";
        console.error("Gagal memuat riwayat admin:", error);
    }
}

async function tampilkanDetailTransaksiAdmin(transaksiId) {
    detailTransaksiAdmin.textContent = "Memuat detail transaksi…";
    try {
        const response = await fetch(
            `http://127.0.0.1:8000/transaksi/${transaksiId}`,
            { credentials: "include" }
        );
        if (response.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return;
        }
        if (!response.ok) {
            throw new Error("Detail transaksi gagal dimuat.");
        }
        const detail = await response.json();
        detailTransaksiAdmin.replaceChildren();
        const judul = document.createElement("h4");
        judul.textContent = `Detail transaksi #${transaksiId}`;
        detailTransaksiAdmin.appendChild(judul);
        const transaksi = detail[0] || {};
        const ringkasan = document.createElement("p");
        ringkasan.textContent =
            `Tanggal: ${formatTanggalAdmin(transaksi.tanggal)} · Total Rp ${Number(transaksi.total || 0).toLocaleString("id-ID")} · Dibayar Rp ${Number(transaksi.uang_diterima || 0).toLocaleString("id-ID")} · Kembalian Rp ${Number(transaksi.kembalian || 0).toLocaleString("id-ID")}`;
        detailTransaksiAdmin.appendChild(ringkasan);
        const wrapperTabel = document.createElement("div");
        wrapperTabel.className = "tabel-admin-wrapper detail-transaksi-wrapper";
        const tabel = document.createElement("table");
        tabel.className = "tabel-admin";
        const thead = document.createElement("thead");
        const barisHeader = document.createElement("tr");
        ["Produk", "Jumlah", "Harga", "Subtotal"].forEach((judulKolom) => {
            const th = document.createElement("th");
            th.textContent = judulKolom;
            barisHeader.appendChild(th);
        });
        thead.appendChild(barisHeader);
        const tbody = document.createElement("tbody");
        detail.forEach((item) => {
            if (!item.nama) {
                return;
            }
            const baris = document.createElement("tr");
            baris.append(
                buatSelTabel(String(item.nama)),
                buatSelTabel(Number(item.jumlah || 0).toLocaleString("id-ID")),
                buatSelTabel(
                    `Rp ${Number(item.harga || 0).toLocaleString("id-ID")}`
                ),
                buatSelTabel(
                    `Rp ${Number(item.subtotal || 0).toLocaleString("id-ID")}`
                )
            );
            tbody.appendChild(baris);
        });
        tabel.append(thead, tbody);
        wrapperTabel.appendChild(tabel);
        detailTransaksiAdmin.appendChild(wrapperTabel);
    } catch (error) {
        detailTransaksiAdmin.textContent =
            "Detail transaksi tidak dapat dimuat.";
        console.error("Gagal memuat detail transaksi:", error);
    }
}

function renderGrafikAdmin(canvasId, type, title, labels, values, label) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) {
        return;
    }
    if (typeof window.Chart !== "function") {
        const pesan = document.createElement("p");
        pesan.textContent = "Library grafik tidak dapat dimuat.";
        canvas.replaceWith(pesan);
        return;
    }
    const grafikLama = grafikAdmin.get(canvasId);
    if (grafikLama) {
        grafikLama.destroy();
    }
    grafikAdmin.set(
        canvasId,
        new window.Chart(canvas, {
            type,
            data: {
                labels,
                datasets: [{
                    label,
                    data: values,
                    borderWidth: 2,
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.25)",
                    tension: 0.25,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    title: { display: true, text: title },
                    tooltip: {
                        enabled: true,
                        callbacks: {
                            label: (context) => {
                                const value = Number(context.raw ?? 0);
                                const formatted = value.toLocaleString("id-ID");
                                return /rp|pendapatan/i.test(label)
                                    ? `${context.label}: Rp ${formatted}`
                                    : `${context.label}: ${formatted} ${label}`;
                            },
                        },
                    },
                    legend: { display: true },
                },
                scales: type === "doughnut" ? {} : {
                    y: { beginAtZero: true },
                    x: {
                        ticks: {
                            autoSkip: true,
                            maxRotation: 0,
                            minRotation: 0,
                            maxTicksLimit: 8,
                        },
                    },
                },
            },
        })
    );
}

function tambahPesanAiAdmin(teks, pengirim) {
    const pesan = document.createElement("article");
    const isAdmin = pengirim === "Anda";
    pesan.className = isAdmin
        ? "pesan-ai-admin pesan-ai-admin-user"
        : "pesan-ai-admin pesan-ai-admin-assistant";
    const avatar = document.createElement("span");
    avatar.className = "pesan-ai-admin-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = isAdmin ? "A" : "AI";
    const konten = document.createElement("div");
    konten.className = "pesan-ai-admin-content";
    const pembicara = document.createElement("strong");
    pembicara.textContent = isAdmin ? "Anda" : "AI Assistant";
    const teksPesan = document.createElement("div");
    teksPesan.className = "pesan-ai-admin-text";
    if (isAdmin) {
        teksPesan.textContent = teks;
    } else {
        renderMarkdownAman(teksPesan, teks);
    }
    const waktu = document.createElement("time");
    waktu.className = "pesan-ai-admin-time";
    waktu.dateTime = new Date().toISOString();
    waktu.textContent = new Intl.DateTimeFormat("id-ID", {
        hour: "2-digit",
        minute: "2-digit",
    }).format(new Date());
    konten.append(pembicara, teksPesan, waktu);
    pesan.append(avatar, konten);
    riwayatAiAdmin.appendChild(pesan);
    riwayatAiAdmin.scrollTop = riwayatAiAdmin.scrollHeight;
    return pesan;
}

function aturTinggiTextareaAiAdmin() {
    inputPertanyaanAiAdmin.style.height = "auto";
    inputPertanyaanAiAdmin.style.height =
        `${Math.min(inputPertanyaanAiAdmin.scrollHeight, 150)}px`;
}

function perbaruiTombolKirimAiAdmin() {
    tombolKirimAiAdmin.disabled =
        aiAdminSedangMemproses || !inputPertanyaanAiAdmin.value.trim();
}

function renderStatusDatabaseAdmin(status) {
    const tables = status.tables || {};
    const missingTables = Object.keys(tables).filter(
        (tableName) => tables[tableName] !== true
    );
    koneksiDatabaseAdmin.textContent =
        status.database_connection === "connected"
            ? "Terhubung"
            : "Tidak tersedia";
    namaDatabaseAdmin.textContent =
        typeof status.database_name === "string"
            ? status.database_name
            : "Tidak tersedia";
    jumlahProdukStatusAdmin.textContent =
        Number.isFinite(status.jumlah_produk_aktif)
            ? Number(status.jumlah_produk_aktif).toLocaleString("id-ID")
            : "Tidak tersedia";
    jumlahTransaksiStatusAdmin.textContent =
        Number.isFinite(status.jumlah_transaksi)
            ? Number(status.jumlah_transaksi).toLocaleString("id-ID")
            : "Tidak tersedia";
    transaksiTerakhirStatusAdmin.textContent = status.transaksi_terakhir
        ? formatTanggalAdmin(status.transaksi_terakhir)
        : "Belum ada transaksi";
    tabelAutentikasiAdmin.textContent =
        tables.app_users === true && tables.app_sessions === true
            ? "Tersedia"
            : "Tidak lengkap";
    pesanStatusDatabaseAdmin.textContent = missingTables.length
        ? `Tabel inti belum tersedia: ${missingTables.join(", ")}.`
        : "Database terhubung dan tabel inti tersedia.";
}

function tandaiStatusDatabaseGagal(pesan) {
    koneksiDatabaseAdmin.textContent = "Tidak tersedia";
    namaDatabaseAdmin.textContent = "—";
    jumlahProdukStatusAdmin.textContent = "—";
    jumlahTransaksiStatusAdmin.textContent = "—";
    transaksiTerakhirStatusAdmin.textContent = "—";
    tabelAutentikasiAdmin.textContent = "Tidak dapat diperiksa";
    pesanStatusDatabaseAdmin.textContent = pesan;
}

function renderDaftarRingkasDashboard(container, items, formatter, emptyText) {
    container.replaceChildren();
    if (!Array.isArray(items) || items.length === 0) {
        const emptyItem = document.createElement("li");
        emptyItem.textContent = emptyText;
        container.appendChild(emptyItem);
        return;
    }

    items.forEach((item) => {
        const row = document.createElement("li");
        row.textContent = formatter(item);
        container.appendChild(row);
    });
}

function renderRingkasanOperasionalDashboard(hasil) {
    renderDaftarRingkasDashboard(
        produkStokTerendahAdmin,
        hasil.produk_stok_terendah,
        (produk) =>
            `${produk.nama} · stok ${Number(produk.stok).toLocaleString("id-ID")}`,
        "Belum ada produk aktif."
    );
    renderDaftarRingkasDashboard(
        produkStokTertinggiAdmin,
        hasil.produk_stok_tertinggi,
        (produk) =>
            `${produk.nama} · stok ${Number(produk.stok).toLocaleString("id-ID")}`,
        "Belum ada produk aktif."
    );
    renderDaftarRingkasDashboard(
        aktivitasTerbaruAdmin,
        hasil.aktivitas_transaksi_terbaru,
        (transaksi) => {
            const tanggal = formatTanggalAdmin(transaksi.tanggal);
            const total = Number(transaksi.total).toLocaleString("id-ID");
            return `#${transaksi.id} · ${tanggal} · Rp ${total}`;
        },
        "Belum ada transaksi."
    );
}

async function kirimPertanyaanAiAdmin(event) {
    event.preventDefault();
    if (aiAdminSedangMemproses) {
        return;
    }

    const pertanyaan = inputPertanyaanAiAdmin.value.trim();
    if (!pertanyaan) {
        statusAiAdmin.textContent = "Tulis pertanyaan terlebih dahulu.";
        return;
    }

    aiAdminSedangMemproses = true;
    tombolKirimAiAdmin.disabled = true;
    inputPertanyaanAiAdmin.disabled = true;
    statusAiAdmin.textContent = "AI sedang memproses…";
    tambahPesanAiAdmin(pertanyaan, "Anda");
    inputPertanyaanAiAdmin.value = "";
    const controller = new AbortController();
    const timeoutId = window.setTimeout(
        () => controller.abort(),
        AI_REQUEST_TIMEOUT_MS
    );
    const pesanMemproses = tambahPesanAiAdmin(
        "Sedang menyiapkan jawaban…",
        "AI Admin"
    );
    pesanMemproses.classList.add("pesan-ai-admin-memproses");
    aturTinggiTextareaAiAdmin();

    try {
        const response = await fetch("http://127.0.0.1:8000/assistant", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfTokenAdmin,
            },
            credentials: "include",
            body: JSON.stringify({
                pertanyaan,
                riwayat: riwayatAiAdminContext.slice(-10).map((pesan) => ({
                    role: pesan.role,
                    content: pesan.content.slice(-4000),
                })),
            }),
            signal: controller.signal,
        });
        if (response.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return;
        }
        const hasil = await response.json();
        if (!response.ok || typeof hasil.jawaban !== "string") {
            throw new Error(
                typeof hasil.detail === "string"
                    ? hasil.detail
                    : "AI Assistant tidak tersedia."
            );
        }
        pesanMemproses.remove();
        tambahPesanAiAdmin(hasil.jawaban, "AI Admin");
        riwayatAiAdminContext.push(
            { role: "user", content: pertanyaan },
            { role: "assistant", content: hasil.jawaban }
        );
        if (riwayatAiAdminContext.length > 10) {
            riwayatAiAdminContext = riwayatAiAdminContext.slice(-10);
        }
        statusAiAdmin.textContent = "";
    } catch (error) {
        pesanMemproses.remove();
        const pesanError = error.name === "AbortError"
            ? "Waktu tunggu habis. Periksa Ollama lalu kirim ulang pertanyaan."
            : error.message === "Failed to fetch"
                ? "Backend atau Ollama tidak dapat dijangkau. Periksa layanan lalu coba lagi."
                : error.message;
        tambahPesanAiAdmin(pesanError, "AI Admin").classList.add(
            "pesan-ai-admin-error"
        );
        statusAiAdmin.textContent = "Jawaban belum tersedia. Pertanyaan dapat dicoba kembali.";
        if (!inputPertanyaanAiAdmin.value) {
            inputPertanyaanAiAdmin.value = pertanyaan;
        }
        console.error("Permintaan AI admin gagal:", error);
    } finally {
        window.clearTimeout(timeoutId);
        aiAdminSedangMemproses = false;
        inputPertanyaanAiAdmin.disabled = false;
        aturTinggiTextareaAiAdmin();
        perbaruiTombolKirimAiAdmin();
        inputPertanyaanAiAdmin.focus();
    }
}

async function muatAnalisisAdmin() {
    statusAnalisisAdmin.textContent = "Memuat data penjualan…";
    try {
        const parameter = new URLSearchParams();
        if (filterAnalisisDariAdmin.value) {
            parameter.set("from_date", filterAnalisisDariAdmin.value);
        }
        if (filterAnalisisSampaiAdmin.value) {
            parameter.set("to_date", filterAnalisisSampaiAdmin.value);
        }
        const query = parameter.toString();
        const suffix = query ? `?${query}` : "";
        const hasil = await kirimPermintaanAdmin(
            `http://127.0.0.1:8000/admin/analisis${suffix}`,
            { method: "GET" }
        );
        omzetAdmin.textContent =
            `Rp ${Number(hasil.total_omzet || 0).toLocaleString("id-ID")}`;
        transaksiAdmin.textContent =
            Number(hasil.jumlah_transaksi || 0).toLocaleString("id-ID");
        rataRataAdmin.textContent =
            `Rp ${Number(hasil.rata_rata_transaksi || 0).toLocaleString("id-ID")}`;
        unitTerjualAdmin.textContent =
            Number(hasil.total_produk_terjual || 0).toLocaleString("id-ID");
        const comparison = hasil.perbandingan_periode;
        if (comparison) {
            perbandinganAnalisisAdmin.textContent =
                comparison.perubahan_omzet_persen === null
                    ? "Perbandingan periode sebelumnya tidak tersedia karena omzet periode sebelumnya nol."
                    : `Perubahan omzet dibanding periode sebelumnya: ${comparison.perubahan_omzet_persen}%.`;
        } else {
            perbandinganAnalisisAdmin.textContent =
                "Pilih kedua tanggal untuk membandingkan periode sebelumnya.";
        }
        jumlahTransaksiDashboardAdmin.textContent =
            Number(hasil.jumlah_transaksi || 0).toLocaleString("id-ID");
        omzetDashboardAdmin.textContent =
            `Rp ${Number(hasil.total_omzet || 0).toLocaleString("id-ID")}`;
        rataTransaksiDashboardAdmin.textContent =
            `Rp ${Number(hasil.rata_rata_transaksi || 0).toLocaleString("id-ID")}`;
        renderRingkasanOperasionalDashboard(hasil);
        if (hasil.jumlah_transaksi === 0) {
            statusDashboardAdmin.textContent =
                "Belum ada transaksi pada rentang periode ini.";
        } else {
            statusDashboardAdmin.textContent = "";
        }

        analisisProdukAdmin.replaceChildren();
        if (!Array.isArray(hasil.produk_terlaris) || hasil.produk_terlaris.length === 0) {
            const barisKosong = document.createElement("tr");
            const selKosong = buatSelTabel("Belum ada data penjualan produk.");
            selKosong.colSpan = 3;
            barisKosong.appendChild(selKosong);
            analisisProdukAdmin.appendChild(barisKosong);
        } else {
            hasil.produk_terlaris.forEach((produk) => {
                const baris = document.createElement("tr");
                baris.append(
                    buatSelTabel(String(produk.nama ?? "—")),
                    buatSelTabel(
                        Number(produk.total_terjual || 0).toLocaleString("id-ID")
                    ),
                    buatSelTabel(
                        `Rp ${Number(produk.total_pendapatan || 0).toLocaleString("id-ID")}`
                    )
                );
                analisisProdukAdmin.appendChild(baris);
            });
        }

        analisisHarianAdmin.replaceChildren();
        const tren = Array.isArray(hasil.tren_harian) ? hasil.tren_harian : [];
        if (tren.length === 0) {
            analisisHarianAdmin.textContent =
                "Belum ada data penjualan untuk grafik.";
        } else {
            const daftarHarian = document.createElement("ul");
            tren.forEach((item) => {
                const baris = document.createElement("li");
                baris.textContent =
                    `${formatTanggalAdmin(item.tanggal, true)}: Rp ${Number(item.omzet || 0).toLocaleString("id-ID")} · ${Number(item.jumlah_transaksi || 0)} transaksi`;
                daftarHarian.appendChild(baris);
            });
            analisisHarianAdmin.appendChild(daftarHarian);
        }
        renderGrafikAdmin(
            "grafik-omzet-admin", "line", "Omzet harian",
            tren.map((item) => formatTanggalAdmin(item.tanggal, true)),
            tren.map((item) => Number(item.omzet || 0)), "Omzet (Rp)"
        );
        renderGrafikAdmin(
            "grafik-transaksi-admin", "bar", "Jumlah transaksi harian",
            tren.map((item) => formatTanggalAdmin(item.tanggal, true)),
            tren.map((item) => Number(item.jumlah_transaksi || 0)), "Transaksi"
        );
        const bestSellers = Array.isArray(hasil.produk_terlaris)
            ? hasil.produk_terlaris.slice(0, 10)
            : [];
        renderGrafikAdmin(
            "grafik-terlaris-admin", "bar", "Produk terlaris berdasarkan unit",
            bestSellers.map((item) => item.nama),
            bestSellers.map((item) => Number(item.total_terjual || 0)), "Unit terjual"
        );
        renderGrafikAdmin(
            "grafik-analisis-omzet-admin", "line", "Tren omzet harian",
            tren.map((item) => formatTanggalAdmin(item.tanggal, true)),
            tren.map((item) => Number(item.omzet || 0)), "Omzet (Rp)"
        );
        renderGrafikAdmin(
            "grafik-analisis-transaksi-admin", "bar", "Tren jumlah transaksi",
            tren.map((item) => formatTanggalAdmin(item.tanggal, true)),
            tren.map((item) => Number(item.jumlah_transaksi || 0)), "Transaksi"
        );
        const revenue = Array.isArray(hasil.pendapatan_per_produk)
            ? hasil.pendapatan_per_produk.slice(0, 10)
            : [];
        renderGrafikAdmin(
            "grafik-kontribusi-admin", "doughnut", "Kontribusi pendapatan produk",
            revenue.map((item) => item.nama),
            revenue.map((item) => Number(item.total_pendapatan || 0)),
            "Pendapatan (Rp)"
        );
        statusAnalisisAdmin.textContent = "";
    } catch (error) {
        statusAnalisisAdmin.textContent = error.message
            || "Analisis belum dapat dimuat. Periksa koneksi database.";
        console.error("Gagal memuat analisis admin:", error);
    }
}

async function muatPenggunaAdmin() {
    statusPenggunaAdmin.textContent = "Memuat akun…";
    try {
        const parameter = new URLSearchParams();
        if (pencarianPenggunaAdmin.value.trim()) {
            parameter.set("q", pencarianPenggunaAdmin.value.trim());
        }
        const query = parameter.toString();
        const pengguna = await kirimPermintaanAdmin(
            `http://127.0.0.1:8000/admin/pengguna${query ? `?${query}` : ""}`,
            { method: "GET" }
        );
        if (!Array.isArray(pengguna)) {
            throw new Error("Respons daftar akun tidak valid.");
        }
        daftarPenggunaAdmin.replaceChildren();
        if (pengguna.length === 0) {
            const row = document.createElement("tr");
            const cell = buatSelTabel("Tidak ada akun yang cocok.");
            cell.colSpan = 4;
            row.appendChild(cell);
            daftarPenggunaAdmin.appendChild(row);
        }
        pengguna.forEach((user) => {
            const row = document.createElement("tr");
            const email = buatSelTabel(String(user.email));
            const role = buatSelTabel(
                user.role === "admin" ? "Admin" : "Kasir"
            );
            const status = buatSelTabel(
                user.is_active ? "Aktif" : "Nonaktif"
            );
            status.className = user.is_active
                ? "status-akun-aktif"
                : "status-akun-nonaktif";
            const actions = document.createElement("td");
            [
                ["Edit email", "email"],
                [user.is_active ? "Nonaktifkan" : "Aktifkan", "status"],
                ["Reset password", "password"],
            ].forEach(([label, action]) => {
                const button = document.createElement("button");
                button.type = "button";
                button.textContent = label;
                button.dataset.aksiPengguna = action;
                button.dataset.userId = String(user.id);
                button.dataset.email = String(user.email);
                button.dataset.active = user.is_active ? "true" : "false";
                button.disabled = !adminMutasiDiizinkan
                    || (
                        action === "status"
                        && String(user.id) === String(idPenggunaAktif)
                        && user.is_active
                    );
                actions.appendChild(button);
            });
            row.append(email, role, status, actions);
            daftarPenggunaAdmin.appendChild(row);
        });
        statusPenggunaAdmin.textContent = pengguna.length
            ? ""
            : "Daftar akun kosong.";
    } catch (error) {
        statusPenggunaAdmin.textContent = error.message;
        console.error("Gagal memuat akun:", error);
    }
}

async function buatPenggunaAdmin(event) {
    event.preventDefault();
    if (!adminMutasiDiizinkan) {
        return;
    }
    const submit = formPenggunaAdmin.querySelector("button[type=submit]");
    submit.disabled = true;
    statusPenggunaAdmin.textContent = "Membuat akun…";
    try {
        const hasil = await kirimPermintaanAdmin(
            "http://127.0.0.1:8000/admin/pengguna",
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    email: emailPenggunaAdmin.value.trim(),
                    password: passwordPenggunaAdmin.value,
                    role: rolePenggunaAdmin.value,
                }),
            }
        );
        formPenggunaAdmin.reset();
        await muatPenggunaAdmin();
        statusPenggunaAdmin.textContent = hasil.pesan;
    } catch (error) {
        statusPenggunaAdmin.textContent = error.message;
    } finally {
        passwordPenggunaAdmin.value = "";
        submit.disabled = !adminMutasiDiizinkan;
    }
}

function mintaPasswordResetAdmin(userId) {
    const dialog = document.createElement("dialog");
    const form = document.createElement("form");
    form.method = "dialog";
    const label = document.createElement("label");
    label.textContent = "Password baru";
    const password = document.createElement("input");
    password.type = "password";
    password.autocomplete = "new-password";
    password.required = true;
    password.minLength = 1;
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.value = "reset";
    submit.textContent = "Reset password";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.textContent = "Batal";
    cancel.addEventListener("click", () => dialog.close());
    label.appendChild(password);
    form.append(label, submit, cancel);
    dialog.appendChild(form);
    document.body.appendChild(dialog);
    dialog.addEventListener(
        "close",
        () => {
            password.value = "";
            dialog.remove();
        },
        { once: true }
    );
    dialog.showModal();
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        submit.disabled = true;
        try {
            const result = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/pengguna/${userId}/reset-password`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ password: password.value }),
                }
            );
            statusPenggunaAdmin.textContent = result.pesan;
            password.value = "";
            dialog.close();
        } catch (error) {
            statusPenggunaAdmin.textContent = error.message;
            submit.disabled = false;
        }
    });
}

async function tanganiAksiPenggunaAdmin(event) {
    const button = event.target.closest("button[data-aksi-pengguna]");
    if (!button || !adminMutasiDiizinkan) {
        return;
    }
    const userId = button.dataset.userId;
    let pesanSukses = "";
    try {
        if (button.dataset.aksiPengguna === "password") {
            mintaPasswordResetAdmin(userId);
            return;
        }
        if (button.dataset.aksiPengguna === "email") {
            const email = window.prompt(
                "Masukkan email akun yang baru:",
                button.dataset.email
            );
            if (email === null || !email.trim()) {
                return;
            }
            const result = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/pengguna/${userId}/email`,
                {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ email: email.trim() }),
                }
            );
            pesanSukses = result.pesan;
        } else {
            const active = button.dataset.active !== "true";
            if (
                !active
                && !window.confirm(
                    "Nonaktifkan akun ini dan cabut seluruh sesi?"
                )
            ) {
                return;
            }
            const result = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/pengguna/${userId}/status`,
                {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ is_active: active }),
                }
            );
            pesanSukses = result.pesan;
        }
        await muatPenggunaAdmin();
        statusPenggunaAdmin.textContent = pesanSukses;
    } catch (error) {
        statusPenggunaAdmin.textContent = error.message;
    }
}

async function muatKasirAdmin() {
    statusKasirAdmin.textContent = "Memuat akun kasir…";
    try {
        const parameter = new URLSearchParams();
        if (pencarianKasirAdmin.value.trim()) {
            parameter.set("q", pencarianKasirAdmin.value.trim());
        }
        if (filterStatusKasirAdmin.value) {
            parameter.set("is_active", filterStatusKasirAdmin.value);
        }
        const query = parameter.toString();
        const kasir = await kirimPermintaanAdmin(
            `http://127.0.0.1:8000/admin/kasir${query ? `?${query}` : ""}`,
            { method: "GET" }
        );
        if (!Array.isArray(kasir)) {
            throw new Error("Respons daftar kasir tidak valid.");
        }
        daftarKasirAdmin.replaceChildren();
        if (kasir.length === 0) {
            const row = document.createElement("tr");
            const cell = buatSelTabel("Tidak ada akun kasir yang cocok.");
            cell.colSpan = 5;
            row.appendChild(cell);
            daftarKasirAdmin.appendChild(row);
        }
        kasir.forEach((user) => {
            const row = document.createElement("tr");
            const name = buatSelTabel(String(user.full_name || ""));
            const email = buatSelTabel(String(user.email));
            const status = buatSelTabel(
                user.is_active ? "Aktif" : "Nonaktif"
            );
            status.className = user.is_active
                ? "status-akun-aktif"
                : "status-akun-nonaktif";
            const created = buatSelTabel(
                user.created_at ? formatTanggalAdmin(user.created_at) : "—"
            );
            const actions = document.createElement("td");
            [
                ["Edit nama/email", "edit"],
                [user.is_active ? "Nonaktifkan" : "Aktifkan", "status"],
                ["Reset password", "password"],
            ].forEach(([label, action]) => {
                const button = document.createElement("button");
                button.type = "button";
                button.textContent = label;
                button.dataset.aksiKasir = action;
                button.dataset.userId = String(user.id);
                button.dataset.fullName = String(user.full_name || "");
                button.dataset.email = String(user.email);
                button.dataset.active = user.is_active ? "true" : "false";
                button.disabled = !adminMutasiDiizinkan;
                actions.appendChild(button);
            });
            row.append(name, email, status, created, actions);
            daftarKasirAdmin.appendChild(row);
        });
        statusKasirAdmin.textContent = kasir.length
            ? ""
            : "Belum ada akun kasir yang sesuai dengan filter.";
    } catch (error) {
        statusKasirAdmin.textContent = error.message;
        console.error("Gagal memuat akun kasir:", error);
    }
}

async function buatKasirAdmin(event) {
    event.preventDefault();
    if (!adminMutasiDiizinkan) {
        return;
    }
    if (passwordKasirAdmin.value !== konfirmasiPasswordKasirAdmin.value) {
        statusKasirAdmin.textContent = "Konfirmasi password tidak cocok.";
        konfirmasiPasswordKasirAdmin.focus();
        return;
    }
    const submit = formKasirAdmin.querySelector("button[type=submit]");
    submit.disabled = true;
    statusKasirAdmin.textContent = "Membuat akun kasir…";
    try {
        const result = await kirimPermintaanAdmin(
            "http://127.0.0.1:8000/admin/kasir",
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    full_name: namaKasirAdmin.value.trim(),
                    email: emailKasirAdmin.value.trim(),
                    password: passwordKasirAdmin.value,
                }),
            }
        );
        formKasirAdmin.reset();
        await muatKasirAdmin();
        statusKasirAdmin.textContent = result.pesan;
    } catch (error) {
        statusKasirAdmin.textContent = error.message;
    } finally {
        passwordKasirAdmin.value = "";
        konfirmasiPasswordKasirAdmin.value = "";
        submit.disabled = !adminMutasiDiizinkan;
    }
}

function mintaPasswordResetKasirAdmin(userId) {
    const dialog = document.createElement("dialog");
    const form = document.createElement("form");
    const passwordLabel = document.createElement("label");
    passwordLabel.textContent = "Password baru";
    const password = document.createElement("input");
    password.type = "password";
    password.autocomplete = "new-password";
    password.required = true;
    const confirmLabel = document.createElement("label");
    confirmLabel.textContent = "Konfirmasi password baru";
    const confirmation = document.createElement("input");
    confirmation.type = "password";
    confirmation.autocomplete = "new-password";
    confirmation.required = true;
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.textContent = "Reset password";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.textContent = "Batal";
    cancel.addEventListener("click", () => dialog.close());
    passwordLabel.appendChild(password);
    confirmLabel.appendChild(confirmation);
    form.append(passwordLabel, confirmLabel, submit, cancel);
    dialog.appendChild(form);
    document.body.appendChild(dialog);
    dialog.addEventListener(
        "close",
        () => {
            password.value = "";
            confirmation.value = "";
            dialog.remove();
        },
        { once: true }
    );
    dialog.showModal();
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (password.value !== confirmation.value) {
            statusKasirAdmin.textContent = "Konfirmasi password tidak cocok.";
            confirmation.focus();
            return;
        }
        submit.disabled = true;
        try {
            const result = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/kasir/${userId}/reset-password`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ password: password.value }),
                }
            );
            statusKasirAdmin.textContent = result.pesan;
            dialog.close();
        } catch (error) {
            statusKasirAdmin.textContent = error.message;
            submit.disabled = false;
        }
    });
}

async function tanganiAksiKasirAdmin(event) {
    const button = event.target.closest("button[data-aksi-kasir]");
    if (!button || !adminMutasiDiizinkan) {
        return;
    }
    const userId = button.dataset.userId;
    try {
        if (button.dataset.aksiKasir === "password") {
            mintaPasswordResetKasirAdmin(userId);
            return;
        }
        if (button.dataset.aksiKasir === "edit") {
            const fullName = window.prompt(
                "Masukkan nama lengkap kasir:",
                button.dataset.fullName
            );
            if (fullName === null || !fullName.trim()) {
                return;
            }
            const email = window.prompt(
                "Masukkan email kasir:",
                button.dataset.email
            );
            if (email === null || !email.trim()) {
                return;
            }
            const result = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/kasir/${userId}`,
                {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        full_name: fullName.trim(),
                        email: email.trim(),
                    }),
                }
            );
            await muatKasirAdmin();
            statusKasirAdmin.textContent = result.pesan;
            return;
        }
        const active = button.dataset.active !== "true";
        if (
            !active
            && !window.confirm(
                "Nonaktifkan akun kasir dan cabut seluruh sesinya? Histori transaksi tetap disimpan."
            )
        ) {
            return;
        }
        const result = await kirimPermintaanAdmin(
            `http://127.0.0.1:8000/admin/kasir/${userId}/status`,
            {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ is_active: active }),
            }
        );
        await muatKasirAdmin();
        statusKasirAdmin.textContent = result.pesan;
    } catch (error) {
        statusKasirAdmin.textContent = error.message;
    }
}

async function muatPrediksiAdmin() {
    statusPrediksiAdmin.textContent = "Menjalankan prediksi…";
    try {
        const hasil = await kirimPermintaanAdmin(
            "http://127.0.0.1:8000/admin/prediksi",
            { method: "GET" }
        );
        periodePrediksiAdmin.textContent =
            `${hasil.metode}. Periode: ${hasil.periode}. MAE dihitung walk-forward bila sedikitnya 4 hari data; hasil merupakan moving average sederhana, bukan jaminan penjualan.`;
        hasilPrediksiAdmin.replaceChildren();
        if (!Array.isArray(hasil.hasil) || hasil.hasil.length === 0) {
            hasilPrediksiAdmin.textContent =
                "Data belum cukup untuk menghasilkan prediksi.";
        } else {
            const wrapper = document.createElement("div");
            wrapper.className = "tabel-admin-wrapper";
            const tabel = document.createElement("table");
            tabel.className = "tabel-admin tabel-prediksi-admin";
            const thead = document.createElement("thead");
            const barisHeader = document.createElement("tr");
            [
                "Produk",
                "Jumlah prediksi",
                "Tanggal prediksi",
                "MAE",
                "Baseline MAE",
            ].forEach((judulKolom) => {
                const th = document.createElement("th");
                th.textContent = judulKolom;
                barisHeader.appendChild(th);
            });
            thead.appendChild(barisHeader);
            const tbody = document.createElement("tbody");
            hasil.hasil.forEach((item) => {
                const baris = document.createElement("tr");
                const formatKesalahan = (nilai) =>
                    nilai === null || nilai === undefined
                        ? "Belum cukup data"
                        : Number(nilai).toLocaleString("id-ID", {
                            maximumFractionDigits: 2,
                        });
                baris.append(
                    buatSelTabel(String(item.nama_produk ?? "—")),
                    buatSelTabel(
                        `${Number(item.prediksi_penjualan || 0).toLocaleString("id-ID")} unit`
                    ),
                    buatSelTabel(formatTanggalAdmin(item.tanggal_prediksi, true)),
                    buatSelTabel(formatKesalahan(item.mae)),
                    buatSelTabel(formatKesalahan(item.mae_baseline))
                );
                tbody.appendChild(baris);
            });
            tabel.append(thead, tbody);
            wrapper.appendChild(tabel);
            hasilPrediksiAdmin.appendChild(wrapper);
        }
        statusPrediksiAdmin.textContent = "";
    } catch (error) {
        statusPrediksiAdmin.textContent =
            "Prediksi belum dapat dijalankan. Periksa data penjualan.";
        console.error("Gagal menjalankan prediksi:", error);
    }
}

async function cariRekomendasiAdmin(event) {
    event.preventDefault();
    const namaProduk = inputNamaProdukRekomendasiAdmin.value.trim();
    if (!namaProduk) {
        statusRekomendasiAdmin.textContent =
            "Masukkan nama produk terlebih dahulu.";
        return;
    }

    tombolRekomendasiAdmin.disabled = true;
    statusRekomendasiAdmin.textContent = "Menghitung rekomendasi…";
    try {
        const hasil = await kirimPermintaanAdmin(
            "http://127.0.0.1:8000/admin/rekomendasi",
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ nama_produk: namaProduk }),
            }
        );
        hasilRekomendasiAdmin.replaceChildren();
        if (!Array.isArray(hasil.hasil) || hasil.hasil.length === 0) {
            hasilRekomendasiAdmin.textContent =
                hasil.pesan || "Belum ada pola rekomendasi yang didukung data transaksi.";
        } else {
            hasil.hasil.forEach((item) => {
                const kartu = document.createElement("article");
                kartu.className = "kartu-rekomendasi-admin";
                const judul = document.createElement("h4");
                judul.textContent = String(item.consequent ?? "Produk");
                const pemicu = document.createElement("p");
                pemicu.textContent =
                    `Pemicu: ${String(item.antecedent ?? namaProduk)}`;
                const metrik = document.createElement("dl");
                metrik.className = "metrik-rekomendasi-admin";
                [
                    ["Support", item.support, true],
                    ["Confidence", item.confidence, true],
                    ["Lift", item.lift, false],
                ].forEach(([label, nilai, persentase]) => {
                    const pasangan = document.createElement("div");
                    const istilah = document.createElement("dt");
                    istilah.textContent = label;
                    const nilaiMetrik = document.createElement("dd");
                    const angka = Number(nilai);
                    nilaiMetrik.textContent = Number.isFinite(angka)
                        ? persentase
                            ? `${(angka * 100).toLocaleString("id-ID", {
                                maximumFractionDigits: 1,
                            })}%`
                            : angka.toLocaleString("id-ID", {
                                maximumFractionDigits: 2,
                            })
                        : "—";
                    pasangan.append(istilah, nilaiMetrik);
                    metrik.appendChild(pasangan);
                });
                const penjelasan = document.createElement("p");
                penjelasan.className = "catatan-admin";
                const confidence = Number(item.confidence);
                const confidenceLabel = Number.isFinite(confidence)
                    ? `${(confidence * 100).toLocaleString("id-ID", {
                        maximumFractionDigits: 1,
                    })}%`
                    : "sebagian";
                penjelasan.textContent =
                    `${confidenceLabel} transaksi yang memuat ${String(item.antecedent ?? namaProduk)} juga memuat ${String(item.consequent ?? "produk rekomendasi")}. Pola ini dapat dipertimbangkan untuk bundling atau penempatan produk, bukan jaminan penjualan.`;
                kartu.append(judul, pemicu, metrik, penjelasan);
                hasilRekomendasiAdmin.appendChild(kartu);
            });
        }
        statusRekomendasiAdmin.textContent = "";
    } catch (error) {
        statusRekomendasiAdmin.textContent =
            "Rekomendasi belum dapat dihitung. Periksa data transaksi.";
        console.error("Gagal menghitung rekomendasi:", error);
    } finally {
        tombolRekomendasiAdmin.disabled = false;
    }
}

function renderProdukAdmin() {
    if (!daftarProdukAdmin) {
        return;
    }

    const kataKunci = inputPencarianProdukAdmin.value
        .trim()
        .toLocaleLowerCase("id-ID");
    const produkCocok = semuaProduk.filter((produk) =>
        produk.nama.toLocaleLowerCase("id-ID").includes(kataKunci)
    );

    daftarProdukAdmin.replaceChildren();

    if (produkCocok.length === 0) {
        const baris = document.createElement("tr");
        const pesan = document.createElement("td");
        pesan.colSpan = 5;
        pesan.textContent = kataKunci
            ? "Tidak ada produk yang cocok dengan pencarian."
            : "Belum ada produk.";
        baris.appendChild(pesan);
        daftarProdukAdmin.appendChild(baris);
        return;
    }

    produkCocok.forEach((produk) => {
        const baris = document.createElement("tr");
        const nama = document.createElement("td");
        const harga = document.createElement("td");
        const stok = document.createElement("td");
        const status = document.createElement("td");
        const aksi = document.createElement("td");
        aksi.className = "tabel-admin-aksi";
        const stokRendah = Number(produk.stok) <= BATAS_STOK_RENDAH;
        const tombolEdit = document.createElement("button");
        const tombolStatus = document.createElement("button");
        const tombolHapus = document.createElement("button");

        nama.textContent = produk.nama;
        harga.textContent = `Rp ${Number(produk.harga).toLocaleString("id-ID")}`;
        stok.textContent = Number(produk.stok).toLocaleString("id-ID");
        const aktif = Boolean(produk.aktif);
        status.className = aktif
            ? (stokRendah ? "stok-rendah" : "stok-aman")
            : "produk-nonaktif";
        status.textContent = aktif
            ? (stokRendah ? "Aktif · stok rendah" : "Aktif")
            : "Nonaktif";
        tombolEdit.type = "button";
        tombolEdit.className = "aksi-edit-produk-admin";
        tombolEdit.textContent = "Edit";
        tombolEdit.disabled = !adminMutasiDiizinkan;
        tombolEdit.dataset.aksiAdmin = "edit-produk";
        tombolEdit.dataset.produkId = String(produk.id);
        tombolStatus.type = "button";
        tombolStatus.className = aktif
            ? "aksi-status-produk-admin aksi-nonaktifkan-produk-admin"
            : "aksi-status-produk-admin aksi-aktifkan-produk-admin";
        tombolStatus.textContent = aktif ? "Nonaktifkan" : "Aktifkan";
        tombolStatus.disabled = !adminMutasiDiizinkan;
        tombolStatus.dataset.aksiAdmin = "status-produk";
        tombolStatus.dataset.produkId = String(produk.id);
        tombolHapus.type = "button";
        tombolHapus.className = "aksi-hapus-produk-admin";
        tombolHapus.textContent = "Hapus aman";
        tombolHapus.disabled = !adminMutasiDiizinkan;
        tombolHapus.dataset.aksiAdmin = "hapus-produk";
        tombolHapus.dataset.produkId = String(produk.id);
        aksi.append(tombolEdit, tombolStatus, tombolHapus);
        baris.append(nama, harga, stok, status, aksi);
        daftarProdukAdmin.appendChild(baris);
    });
}

function renderPilihanProdukStokAdmin() {
    const pilihanTerpilih = pilihanProdukStokAdmin.value;
    pilihanProdukStokAdmin.replaceChildren();

    const pilihanAwal = document.createElement("option");
    pilihanAwal.value = "";
    pilihanAwal.textContent = "Pilih produk";
    pilihanProdukStokAdmin.appendChild(pilihanAwal);

    semuaProduk.filter((produk) => Boolean(produk.aktif)).forEach((produk) => {
        const pilihan = document.createElement("option");
        pilihan.value = String(produk.id);
        pilihan.textContent = produk.nama;
        pilihanProdukStokAdmin.appendChild(pilihan);
    });

    if (semuaProduk.some((produk) => String(produk.id) === pilihanTerpilih)) {
        pilihanProdukStokAdmin.value = pilihanTerpilih;
    }
}

function renderRingkasanStokAdmin() {
    const produkAktif = semuaProduk.filter((produk) => Boolean(produk.aktif));
    jumlahProdukStokAdmin.textContent =
        produkAktif.length.toLocaleString("id-ID");
    const stokAktif = produkAktif.map((produk) => Number(produk.stok));
    jumlahPersediaanStokAdmin.textContent = stokAktif.every(
        (stok) => Number.isSafeInteger(stok) && stok >= 0
    )
        ? stokAktif.reduce((total, stok) => total + stok, 0)
            .toLocaleString("id-ID")
        : "—";
    jumlahStokRendahStokAdmin.textContent = produkAktif.filter(
        (produk) => Number(produk.stok) <= BATAS_STOK_RENDAH
    ).length.toLocaleString("id-ID");
    jumlahStokHabisAdmin.textContent = produkAktif.filter(
        (produk) => Number(produk.stok) === 0
    ).length.toLocaleString("id-ID");

    daftarStokAdmin.replaceChildren();
    if (semuaProduk.length === 0) {
        const row = document.createElement("tr");
        const cell = buatSelTabel("Belum ada produk pada database.");
        cell.colSpan = 3;
        row.appendChild(cell);
        daftarStokAdmin.appendChild(row);
        return;
    }

    semuaProduk.forEach((produk) => {
        const row = document.createElement("tr");
        const nama = buatSelTabel(String(produk.nama ?? "—"));
        const stok = Number(produk.stok);
        const jumlah = buatSelTabel(
            Number.isFinite(stok) ? stok.toLocaleString("id-ID") : "—"
        );
        const kondisi = buatSelTabel(
            !produk.aktif
                ? "Nonaktif"
                : stok === 0
                    ? "Habis"
                    : stok <= BATAS_STOK_RENDAH
                        ? "Rendah"
                        : "Aman"
        );
        kondisi.className = !produk.aktif
            ? "produk-nonaktif"
            : stok === 0
                ? "stok-habis"
                : stok <= BATAS_STOK_RENDAH
                    ? "stok-rendah"
                    : "stok-aman";
        row.append(nama, jumlah, kondisi);
        daftarStokAdmin.appendChild(row);
    });
}

function aturKontrolMutasiAdmin(diizinkan) {
    adminMutasiDiizinkan = diizinkan;
    formProdukAdminFieldset.disabled = !diizinkan;
    formStokAdminFieldset.disabled = !diizinkan;
    formPenggunaAdminFieldset.disabled = !diizinkan;
    formKasirAdminFieldset.disabled = !diizinkan;
    tombolBatalEditProdukAdmin.hidden = idProdukEditAdmin.value === "";
    tombolBatalEditProdukAdmin.disabled =
        !diizinkan || idProdukEditAdmin.value === "";
    renderProdukAdmin();
}

function kembaliKeLogin(pesan = "") {
    roleAktif = "";
    idPenggunaAktif = null;
    adminMutasiDiizinkan = false;
    keranjang = [];
    semuaProduk = [];
    tampilkanKeranjang();
    daftarProduk.replaceChildren();
    daftarProdukAdmin.replaceChildren();
    pilihanProdukStokAdmin.replaceChildren();
    daftarRiwayatKasir.replaceChildren();
    daftarRiwayatAdmin.replaceChildren();
    ringkasanRiwayatAdmin.textContent = "";
    daftarPenggunaAdmin.replaceChildren();
    statusPenggunaAdmin.textContent = "";
    formPenggunaAdmin.reset();
    batalkanEditProdukAdmin();
    formStokAdmin.reset();
    detailTransaksiAdmin.replaceChildren();
    riwayatAiAdminContext = [];
    riwayatAiAdmin.replaceChildren();
    tambahPesanAiAdmin(
        "AI Admin siap membantu pertanyaan operasional.",
        "AI Admin"
    );
    analisisProdukAdmin.replaceChildren();
    analisisHarianAdmin.replaceChildren();
    hasilPrediksiAdmin.replaceChildren();
    hasilRekomendasiAdmin.replaceChildren();
    produkStokTerendahAdmin.replaceChildren();
    produkStokTertinggiAdmin.replaceChildren();
    aktivitasTerbaruAdmin.replaceChildren();
    omzetAdmin.textContent = "—";
    transaksiAdmin.textContent = "—";
    rataRataAdmin.textContent = "—";
    unitTerjualAdmin.textContent = "—";
    jumlahTransaksiDashboardAdmin.textContent = "—";
    omzetDashboardAdmin.textContent = "—";
    rataTransaksiDashboardAdmin.textContent = "—";
    jumlahProdukAdmin.textContent = "—";
    jumlahStokRendahAdmin.textContent = "—";
    jumlahProdukStokAdmin.textContent = "—";
    jumlahPersediaanStokAdmin.textContent = "—";
    jumlahStokRendahStokAdmin.textContent = "—";
    jumlahStokHabisAdmin.textContent = "—";
    daftarStokAdmin.replaceChildren();
    periodePrediksiAdmin.textContent = "";
    statusAnalisisAdmin.textContent = "";
    perbandinganAnalisisAdmin.textContent = "";
    statusDashboardAdmin.textContent = "";
    koneksiDatabaseAdmin.textContent = "—";
    namaDatabaseAdmin.textContent = "—";
    jumlahProdukStatusAdmin.textContent = "—";
    jumlahTransaksiStatusAdmin.textContent = "—";
    transaksiTerakhirStatusAdmin.textContent = "—";
    tabelAutentikasiAdmin.textContent = "—";
    pesanStatusDatabaseAdmin.textContent = "";
    statusAiAdmin.textContent = "";
    inputPertanyaanAiAdmin.value = "";
    aturTinggiTextareaAiAdmin();
    perbaruiTombolKirimAiAdmin();
    inputPertanyaanAi.value = "";
    statusAi.textContent = "";
    statusPrediksiAdmin.textContent = "";
    statusRekomendasiAdmin.textContent = "";
    inputNamaProdukRekomendasiAdmin.value = "";
    grafikAdmin.forEach((grafik) => grafik.destroy());
    grafikAdmin.clear();
    riwayatAi.replaceChildren();
    formLoginAdmin.reset();
    tambahPesanAi(
        "AI siap membantu pertanyaan operasional kasir.",
        "Kasir AI Assistant"
    );
    aplikasiTerautentikasi.hidden = true;
    headerAplikasi.hidden = true;
    document.body.removeAttribute("data-role");
    dashboardAdmin.classList.remove("sidebar-open");
    tombolSidebarAdmin.setAttribute("aria-expanded", "false");
    loginApp.hidden = false;
    pilihanRoleLogin.hidden = false;
    formLoginAdmin.hidden = true;
    statusLogin.textContent = pesan;
    tombolLogoutAdmin.hidden = true;
    tombolLogoutKasir.hidden = true;
    hapusTokenCsrfAdmin();
    aturKontrolMutasiAdmin(false);
}

function tampilkanAplikasiUntukRole(role) {
    roleAktif = role;
    dashboardAdmin.classList.toggle("admin-view-dashboard", role === "admin");
    loginApp.hidden = true;
    headerAplikasi.hidden = role === "admin";
    aplikasiTerautentikasi.hidden = false;
    tombolLogoutAdmin.hidden = role !== "admin";
    tombolLogoutKasir.hidden = role !== "cashier";
    document.body.dataset.role = role;
    labelRoleAktif.textContent =
        role === "admin" ? "Dashboard Admin" : "Dashboard Kasir";
    tampilanBerdasarkanRole.forEach((tampilan) => {
        tampilan.hidden = tampilan.dataset.roleView !== role;
    });
    if (role === "cashier") {
        pilihPanelKasir("dashboard");
    }
}

async function periksaOtorisasiAdmin() {
    try {
        const responseIdentitas = await fetch(`${AUTH_URL}/me`, {
            credentials: "include",
        });
        if (responseIdentitas.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return false;
        }
        if (!responseIdentitas.ok) {
            throw new Error("Pemeriksaan sesi gagal.");
        }

        const identitas = await responseIdentitas.json();
        if (!["admin", "cashier"].includes(identitas.role)) {
            kembaliKeLogin("Peran akun tidak diizinkan.");
            return false;
        }
        if (!csrfTokenAdmin) {
            kembaliKeLogin(
                "Token keamanan sesi tidak tersedia. Silakan masuk kembali."
            );
            return false;
        }
        idPenggunaAktif = identitas.id;

        tampilkanAplikasiUntukRole(identitas.role);
        if (identitas.role === "cashier") {
            aturKontrolMutasiAdmin(false);
            const produkDimuat = await tampilkanProduk();
            if (!produkDimuat) {
                return false;
            }
            tampilkanKeranjang();
            return false;
        }

        const response = await fetch(ADMIN_STATUS_URL, {
            credentials: "include",
        });
        if (response.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return false;
        }
        if (!response.ok) {
            let detail = "Status database admin tidak tersedia.";
            try {
                const errorResponse = await response.json();
                if (typeof errorResponse.detail === "string") {
                    detail = errorResponse.detail;
                }
            } catch (error) {
                console.error("Respons status database tidak valid:", error);
            }
            throw new Error(detail);
        }

        const status = await response.json();
        renderStatusDatabaseAdmin(status);
        const diizinkan = status.mutasi_produk_diizinkan === true;
        aturKontrolMutasiAdmin(diizinkan);
        const produkDimuat = await tampilkanProduk();
        if (!produkDimuat) {
            return false;
        }
        const produkAdminDimuat = await muatProdukAdmin();
        if (!produkAdminDimuat) {
            return false;
        }
        document.querySelector(".dashboard-admin-status").textContent =
            diizinkan
                ? "Sesi admin aktif; database dan tabel inti tersedia."
                : "Sesi admin aktif; fitur mutasi terkunci karena struktur database belum lengkap.";
        if (diizinkan) {
            await muatAnalisisAdmin();
        }
        return diizinkan;
    } catch (error) {
        aturKontrolMutasiAdmin(false);
        if (roleAktif === "admin") {
            document.querySelector(".dashboard-admin-status").textContent =
                `Sesi admin aktif, tetapi status database tidak tersedia: ${error.message}`;
            tandaiStatusDatabaseGagal(error.message);
        } else {
            statusLogin.textContent =
                "Pemeriksaan sesi gagal. Periksa koneksi backend lalu coba lagi.";
        }
        console.error("Gagal memeriksa otorisasi admin:", error);
        return false;
    }
}

async function masukAdmin(event) {
    event.preventDefault();
    if (!roleLoginDipilih) {
        statusLogin.textContent = "Pilih peran login terlebih dahulu.";
        return;
    }
    tombolLoginAdmin.disabled = true;
    tombolLoginAdmin.textContent = "Memeriksa…";
    statusLogin.textContent = "Memeriksa kredensial…";

    try {
        const response = await fetch(`${AUTH_URL}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
                email: inputEmailLoginAdmin.value.trim(),
                password: inputPasswordLoginAdmin.value,
            }),
        });
        const hasil = await response.json();
        if (!response.ok) {
            throw new Error(
                typeof hasil.detail === "string"
                    ? hasil.detail
                    : "Login ditolak."
            );
        }

        simpanTokenCsrfAdmin(hasil.csrf_token);
        if (hasil.user.role !== roleLoginDipilih) {
            await fetch(`${AUTH_URL}/logout`, {
                method: "POST",
                headers: { "X-CSRF-Token": csrfTokenAdmin },
                credentials: "include",
            });
            kembaliKeLogin(
                "Akun tidak cocok dengan pilihan login. Pilih peran yang benar."
            );
            return;
        }
        inputPasswordLoginAdmin.value = "";
        await periksaOtorisasiAdmin();
    } catch (error) {
        statusLogin.textContent = error.message;
    } finally {
        inputPasswordLoginAdmin.value = "";
        tombolLoginAdmin.disabled = false;
        tombolLoginAdmin.textContent = "Masuk";
    }
}

async function keluarAdmin(event) {
    const tombolLogout = event.currentTarget;
    tombolLogout.disabled = true;
    try {
        const response = await fetch(`${AUTH_URL}/logout`, {
            method: "POST",
            headers: { "X-CSRF-Token": csrfTokenAdmin },
            credentials: "include",
        });
        if (response.status === 401) {
            kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            return;
        }
        const hasil = await response.json();
        if (!response.ok) {
            throw new Error(
                typeof hasil.detail === "string"
                    ? hasil.detail
                    : "Logout ditolak."
            );
        }

        hapusTokenCsrfAdmin();
        keranjang = [];
        tampilkanKeranjang();
        kembaliKeLogin(hasil.pesan || "Sesi berhasil diakhiri.");
    } catch (error) {
        aturKontrolMutasiAdmin(false);
        statusLogin.textContent = error.message;
        console.error("Gagal mengakhiri sesi admin:", error);
    } finally {
        tombolLogout.disabled = false;
    }
}

async function kirimPermintaanAdmin(url, opsi) {
    const response = await fetch(url, {
        ...opsi,
        headers: {
            ...(opsi.headers || {}),
            "X-CSRF-Token": csrfTokenAdmin,
        },
        credentials: "include",
    });
    if (response.status === 401) {
        kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
        throw new Error("Sesi berakhir. Silakan masuk kembali.");
    }
    let hasil;

    try {
        hasil = await response.json();
    } catch (error) {
        throw new Error("Server mengembalikan respons yang tidak valid.");
    }

    if (!response.ok) {
        const pesan = typeof hasil.detail === "string"
            ? hasil.detail
            : "Permintaan admin ditolak.";
        throw new Error(pesan);
    }

    return hasil;
}

async function perbaruiDaftarSetelahMutasi(statusElement, pesanSukses) {
    const daftarBerhasilDimuat = await muatProdukAdmin();
    statusElement.textContent = daftarBerhasilDimuat
        ? pesanSukses
        : `${pesanSukses} Namun, daftar produk gagal dimuat ulang.`;
}

function batalkanEditProdukAdmin() {
    formProdukAdmin.reset();
    idProdukEditAdmin.value = "";
    judulFormProdukAdmin.textContent = "Tambah produk";
    tombolSimpanProdukAdmin.textContent = "Tambah produk";
    inputStokAwalAdmin.disabled = false;
    inputStokAwalAdmin.required = true;
    tombolBatalEditProdukAdmin.hidden = true;
    tombolBatalEditProdukAdmin.disabled =
        !adminMutasiDiizinkan || idProdukEditAdmin.value === "";
}

async function simpanProdukAdmin(event) {
    event.preventDefault();
    if (!adminMutasiDiizinkan) {
        return;
    }

    const nama = inputNamaProdukAdmin.value.trim();
    const harga = Number(inputHargaProdukAdmin.value);
    const produkId = idProdukEditAdmin.value;
    const sedangEdit = produkId !== "";
    const payload = { nama, harga };

    if (!nama || !Number.isInteger(harga) || harga <= 0) {
        statusAdminProduk.textContent =
            "Nama wajib diisi dan harga harus bilangan bulat lebih besar dari nol.";
        return;
    }

    if (!sedangEdit) {
        const stokAwal = Number(inputStokAwalAdmin.value);
        if (!Number.isInteger(stokAwal) || stokAwal < 0) {
            statusAdminProduk.textContent =
                "Stok awal harus bilangan bulat nol atau lebih.";
            return;
        }
        payload.stok = stokAwal;
    }

    tombolSimpanProdukAdmin.disabled = true;
    try {
        const hasil = await kirimPermintaanAdmin(
            sedangEdit ? `${API_URL}/${produkId}` : API_URL,
            {
                method: sedangEdit ? "PUT" : "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            }
        );
        batalkanEditProdukAdmin();
        await perbaruiDaftarSetelahMutasi(
            statusAdminProduk,
            hasil.pesan || "Produk berhasil disimpan."
        );
    } catch (error) {
        statusAdminProduk.textContent = error.message;
    } finally {
        tombolSimpanProdukAdmin.disabled = false;
    }
}

function mulaiEditProdukAdmin(produkId) {
    if (!adminMutasiDiizinkan) {
        return;
    }

    const produk = semuaProduk.find(
        (item) => String(item.id) === String(produkId)
    );
    if (!produk) {
        statusAdminProduk.textContent = "Produk tidak ditemukan pada daftar.";
        return;
    }

    idProdukEditAdmin.value = String(produk.id);
    inputNamaProdukAdmin.value = produk.nama;
    inputHargaProdukAdmin.value = String(produk.harga);
    inputStokAwalAdmin.disabled = true;
    inputStokAwalAdmin.required = false;
    judulFormProdukAdmin.textContent = "Edit produk";
    tombolSimpanProdukAdmin.textContent = "Simpan perubahan";
    tombolBatalEditProdukAdmin.hidden = false;
    tombolBatalEditProdukAdmin.disabled = false;
    statusAdminProduk.textContent =
        "Edit hanya mengubah nama dan harga; stok dikelola terpisah.";
    inputNamaProdukAdmin.focus();
}

async function tanganiAksiProdukAdmin(event) {
    const tombol = event.target.closest("button[data-aksi-admin]");
    if (!adminMutasiDiizinkan || !tombol || tombol.disabled) {
        return;
    }

    const produkId = tombol.dataset.produkId;
    if (tombol.dataset.aksiAdmin === "edit-produk") {
        mulaiEditProdukAdmin(produkId);
        return;
    }

    if (tombol.dataset.aksiAdmin === "status-produk") {
        const produk = semuaProduk.find(
            (item) => String(item.id) === String(produkId)
        );
        if (!produk) {
            statusAdminProduk.textContent = "Produk tidak ditemukan.";
            return;
        }
        try {
            const response = await kirimPermintaanAdmin(
                `http://127.0.0.1:8000/admin/produk/${produkId}/status?aktif=${!Boolean(produk.aktif)}`,
                { method: "PATCH" }
            );
            await perbaruiDaftarSetelahMutasi(
                statusAdminProduk,
                response.pesan || "Status produk berhasil diperbarui."
            );
        } catch (error) {
            statusAdminProduk.textContent = error.message;
        }
        return;
    }

    if (
        tombol.dataset.aksiAdmin !== "hapus-produk"
        || !window.confirm(
            "Hapus produk ini? Produk dengan riwayat transaksi akan dinonaktifkan."
        )
    ) {
        return;
    }

    try {
        const hasil = await kirimPermintaanAdmin(
            `${API_URL}/${produkId}`,
            { method: "DELETE" }
        );
        await perbaruiDaftarSetelahMutasi(
            statusAdminProduk,
            hasil.pesan || "Produk berhasil dihapus atau dinonaktifkan."
        );
    } catch (error) {
        statusAdminProduk.textContent = error.message;
    }
}

async function sesuaikanStokAdmin(event) {
    event.preventDefault();
    if (!adminMutasiDiizinkan) {
        return;
    }

    const operasi = event.submitter && event.submitter.value;
    const produkId = Number(pilihanProdukStokAdmin.value);
    const jumlah = Number(inputJumlahPerubahanStokAdmin.value);

    if (
        !["tambah", "kurangi"].includes(operasi)
        || !Number.isInteger(produkId)
        || produkId <= 0
        || !Number.isInteger(jumlah)
        || jumlah <= 0
    ) {
        statusAdminStok.textContent =
            "Pilih produk dan operasi, lalu masukkan jumlah bilangan bulat di atas nol.";
        return;
    }

    const produk = semuaProduk.find(
        (item) => Number(item.id) === produkId && Boolean(item.aktif)
    );
    if (!produk) {
        statusAdminStok.textContent =
            "Produk aktif tidak ditemukan. Muat ulang daftar produk.";
        return;
    }
    if (operasi === "kurangi" && jumlah > Number(produk.stok)) {
        statusAdminStok.textContent =
            `Stok tidak mencukupi. Stok tersedia: ${Number(produk.stok).toLocaleString("id-ID")} unit.`;
        return;
    }

    const tombolKirim = event.submitter;
    tombolKirim.disabled = true;
    try {
        const hasil = await kirimPermintaanAdmin(
            `${API_URL}/${produkId}/stok`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ operasi, jumlah }),
            }
        );
        inputJumlahPerubahanStokAdmin.value = "";
        const stokAktual = hasil.data && Number(hasil.data.stok);
        const pesanSukses = Number.isInteger(stokAktual)
            ? `${hasil.pesan || "Stok produk berhasil diperbarui."} Stok aktual: ${stokAktual.toLocaleString("id-ID")} unit.`
            : `${hasil.pesan || "Perubahan stok berhasil disimpan."} Nilai stok aktual tidak tersedia pada respons.`;
        await perbaruiDaftarSetelahMutasi(
            statusAdminStok,
            pesanSukses
        );
    } catch (error) {
        statusAdminStok.textContent = error.message;
    } finally {
        tombolKirim.disabled = !adminMutasiDiizinkan;
    }
}

function tambahKeKeranjang(produk) {
    const produkAda = keranjang.find((item) => item.id === produk.id);

    if (produkAda) {
        if (produkAda.jumlah >= produk.stok) {
            alert("Jumlah pembelian sudah mencapai stok!");
            return;
        }

        produkAda.jumlah += 1;
    } else {
        if (produk.stok <= 0) {
            alert("Stok produk habis!");
            return;
        }

        keranjang.push({
            id: produk.id,
            nama: produk.nama,
            harga: produk.harga,
            stok: produk.stok,
            jumlah: 1
        });
    }

    tampilkanKeranjang();
}

function ubahJumlahKeranjang(produkId, perubahan) {
    const produk = keranjang.find((item) => item.id === produkId);

    if (!produk) {
        return;
    }

    if (perubahan > 0 && produk.jumlah >= produk.stok) {
        alert("Jumlah pembelian sudah mencapai stok!");
        return;
    }

    produk.jumlah += perubahan;

    if (produk.jumlah <= 0) {
        hapusDariKeranjang(produkId);
        return;
    }

    tampilkanKeranjang();
}

function tampilkanKeranjang() {
    const daftarKeranjang = document.getElementById("daftar-keranjang");
    const jumlahKeranjang = document.getElementById("jumlah-keranjang");
    const totalKeranjang = document.getElementById("total-keranjang");

    daftarKeranjang.replaceChildren();

    let jumlah = 0;
    let total = 0;

    if (keranjang.length === 0) {
        daftarKeranjang.textContent = "Keranjang masih kosong.";
    }

    keranjang.forEach((item) => {
        jumlah += item.jumlah;
        total += item.harga * item.jumlah;

        const baris = document.createElement("div");
        const nama = document.createElement("p");
        nama.textContent = item.nama;

        const harga = document.createElement("p");
        harga.textContent =
            `Rp ${item.harga.toLocaleString("id-ID")} x ${item.jumlah}`;

        const subtotal = document.createElement("p");
        subtotal.textContent =
            `Subtotal: Rp ${(item.harga * item.jumlah).toLocaleString("id-ID")}`;

        const kontrolJumlah = document.createElement("div");
        kontrolJumlah.className = "kontrol-jumlah";

        const tombolKurangi = document.createElement("button");
        tombolKurangi.type = "button";
        tombolKurangi.className = "tombol-kurangi";
        tombolKurangi.textContent = "−";
        tombolKurangi.setAttribute(
            "aria-label",
            `Kurangi jumlah ${item.nama}`
        );
        tombolKurangi.addEventListener("click", () => {
            ubahJumlahKeranjang(item.id, -1);
        });

        const jumlahItem = document.createElement("span");
        jumlahItem.textContent = `Jumlah: ${item.jumlah}`;
        jumlahItem.setAttribute("aria-live", "polite");

        const tombolTambah = document.createElement("button");
        tombolTambah.type = "button";
        tombolTambah.className = "tombol-tambah";
        tombolTambah.textContent = "+";
        tombolTambah.setAttribute(
            "aria-label",
            `Tambah jumlah ${item.nama}`
        );
        tombolTambah.addEventListener("click", () => {
            ubahJumlahKeranjang(item.id, 1);
        });

        const tombolHapus = document.createElement("button");
        tombolHapus.type = "button";
        tombolHapus.className = "tombol-hapus";
        tombolHapus.textContent = "Hapus";
        tombolHapus.addEventListener("click", () => {
            hapusDariKeranjang(item.id);
        });

        kontrolJumlah.append(
            tombolKurangi,
            jumlahItem,
            tombolTambah,
            tombolHapus
        );
        baris.append(nama, harga, subtotal, kontrolJumlah);
        daftarKeranjang.appendChild(baris);
    });

    jumlahKeranjang.textContent = jumlah;
    totalKeranjang.textContent = total.toLocaleString("id-ID");
}

function hapusDariKeranjang(produkId) {
    keranjang = keranjang.filter((item) => item.id !== produkId);
    tampilkanKeranjang();
}

function tambahBarisStruk(teks, tebal = false) {
    const baris = document.createElement("p");

    if (tebal) {
        const teksTebal = document.createElement("strong");
        teksTebal.textContent = teks;
        baris.appendChild(teksTebal);
    } else {
        baris.textContent = teks;
    }

    hasilTransaksi.appendChild(baris);
}

function tampilkanStruk(hasil, items) {
    hasilTransaksi.replaceChildren();

    const judul = document.createElement("h3");
    judul.textContent = `✓ ${hasil.pesan}`;
    hasilTransaksi.appendChild(judul);

    tambahBarisStruk("--------------------------------");
    tambahBarisStruk("Kasir AI Store", true);
    tambahBarisStruk(`ID Transaksi: #${hasil.transaksi_id}`);
    tambahBarisStruk("--------------------------------");

    items.forEach((item) => {
        tambahBarisStruk(`${item.nama} x ${item.jumlah}`);
        tambahBarisStruk(
            `Subtotal: Rp ${(item.harga * item.jumlah).toLocaleString("id-ID")}`
        );
    });

    tambahBarisStruk("--------------------------------");
    tambahBarisStruk(
        `Total Belanja: Rp ${hasil.total.toLocaleString("id-ID")}`
    );
    tambahBarisStruk(
        `Uang Dibayar: Rp ${hasil.uang_diterima.toLocaleString("id-ID")}`
    );
    tambahBarisStruk(
        `Kembalian: Rp ${hasil.kembalian.toLocaleString("id-ID")}`,
        true
    );
    tambahBarisStruk("--------------------------------");
    tambahBarisStruk("Terima kasih telah berbelanja!");

    const tombolCetak = document.createElement("button");
    tombolCetak.type = "button";
    tombolCetak.textContent = "Cetak Struk";
    tombolCetak.addEventListener("click", () => window.print());
    hasilTransaksi.appendChild(tombolCetak);
}

async function prosesCheckout() {
    if (keranjang.length === 0) {
        hasilTransaksi.textContent = "Keranjang masih kosong.";
        return;
    }

    const uangDibayar = Number(inputUangDibayar.value);

    if (!Number.isInteger(uangDibayar) || uangDibayar < 0) {
        hasilTransaksi.textContent = "Masukkan nominal pembayaran yang valid.";
        return;
    }

    const itemsTransaksi = keranjang.map((item) => ({ ...item }));
    const dataTransaksi = {
        items: itemsTransaksi.map((item) => ({
            produk_id: item.id,
            jumlah: item.jumlah
        })),
        uang_dibayar: uangDibayar
    };

    tombolCheckout.disabled = true;

    try {
        const response = await fetch("http://127.0.0.1:8000/transaksi", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfTokenAdmin,
            },
            credentials: "include",
            body: JSON.stringify(dataTransaksi)
        });

        const hasil = await response.json();

        if (!response.ok) {
            if (response.status === 401) {
                kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            }
            hasilTransaksi.textContent =
                typeof hasil.detail === "string"
                    ? hasil.detail
                    : "Transaksi ditolak. Periksa kembali data pembayaran.";
            return;
        }

        tampilkanStruk(hasil, itemsTransaksi);
        keranjang = [];
        inputUangDibayar.value = "";
        tampilkanKeranjang();
        await tampilkanProduk();
    } catch (error) {
        hasilTransaksi.textContent =
            "Hasil checkout belum dapat dipastikan. Periksa riwayat transaksi sebelum mencoba kembali.";
        console.error("Gagal memastikan hasil checkout:", error);
    } finally {
        tombolCheckout.disabled = false;
    }
}

function buatIkonAi() {
    const namespaceSvg = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(namespaceSvg, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "24");
    svg.setAttribute("height", "24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.8");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");

    const antena = document.createElementNS(namespaceSvg, "path");
    antena.setAttribute("d", "M12 3v2M5 10V8a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v2");

    const kepala = document.createElementNS(namespaceSvg, "rect");
    kepala.setAttribute("x", "4");
    kepala.setAttribute("y", "10");
    kepala.setAttribute("width", "16");
    kepala.setAttribute("height", "10");
    kepala.setAttribute("rx", "3");

    const mataKiri = document.createElementNS(namespaceSvg, "circle");
    mataKiri.setAttribute("cx", "9");
    mataKiri.setAttribute("cy", "14");
    mataKiri.setAttribute("r", "1");

    const mataKanan = document.createElementNS(namespaceSvg, "circle");
    mataKanan.setAttribute("cx", "15");
    mataKanan.setAttribute("cy", "14");
    mataKanan.setAttribute("r", "1");

    svg.append(antena, kepala, mataKiri, mataKanan);
    return svg;
}

function ubahStatusKoneksiAi(status, teks) {
    indikatorKoneksiAi.className = `ai-status-dot ai-status-dot-${status}`;
    statusKoneksiAi.textContent = teks;
}

function tambahPesanAi(
    teks,
    pengirim,
    kelas = "pesan-ai-assistant",
    sedangMemproses = false
) {
    const pesan = document.createElement("article");
    pesan.className = `pesan-ai ${kelas}`;

    if (kelas.includes("assistant")) {
        const avatar = document.createElement("span");
        avatar.className = "pesan-ai-avatar";
        avatar.setAttribute("aria-hidden", "true");
        avatar.appendChild(buatIkonAi());
        pesan.appendChild(avatar);
    }

    const konten = document.createElement("div");
    konten.className = "pesan-ai-konten";

    const namaPengirim = document.createElement("p");
    namaPengirim.className = "pesan-ai-pengirim";
    namaPengirim.textContent = pengirim;

    const isiPesan = document.createElement(
        kelas.includes("assistant") ? "div" : "p"
    );
    isiPesan.className = "pesan-ai-teks";
    if (kelas.includes("assistant")) {
        renderMarkdownAman(isiPesan, teks);
    } else {
        isiPesan.textContent = teks;
    }

    konten.append(namaPengirim, isiPesan);

    if (sedangMemproses) {
        const titikMemuat = document.createElement("span");
        titikMemuat.className = "ai-typing-dots";
        titikMemuat.setAttribute("aria-hidden", "true");
        for (let jumlah = 0; jumlah < 3; jumlah += 1) {
            titikMemuat.appendChild(document.createElement("span"));
        }
        isiPesan.appendChild(titikMemuat);
    }

    pesan.appendChild(konten);
    riwayatAi.appendChild(pesan);
    riwayatAi.scrollTop = riwayatAi.scrollHeight;
    return pesan;
}

async function kirimPertanyaanAi(event) {
    event.preventDefault();

    if (aiSedangMemproses) {
        return;
    }

    const pertanyaan = inputPertanyaanAi.value.trim();

    if (!pertanyaan) {
        statusAi.textContent = "Silakan tulis pertanyaan terlebih dahulu.";
        inputPertanyaanAi.focus();
        return;
    }

    aiSedangMemproses = true;
    tambahPesanAi(pertanyaan, "Anda", "pesan-ai-pengguna");
    inputPertanyaanAi.value = "";
    statusAi.textContent = "AI sedang memproses...";
    tombolKirimAi.disabled = true;
    inputPertanyaanAi.disabled = true;
    chipSaranAi.forEach((chip) => {
        chip.disabled = true;
    });
    ubahStatusKoneksiAi("checking", "Menghubungkan ke AI...");

    const pesanMemproses = tambahPesanAi(
        "Sedang berpikir",
        "Kasir AI Assistant",
        "pesan-ai-assistant pesan-ai-memproses",
        true
    );
    const controller = new AbortController();
    const timeoutId = window.setTimeout(
        () => controller.abort(),
        AI_REQUEST_TIMEOUT_MS
    );

    try {
        const response = await fetch("http://127.0.0.1:8000/assistant", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfTokenAdmin,
            },
            credentials: "include",
            body: JSON.stringify({ pertanyaan }),
            signal: controller.signal,
        });

        if (!response.ok) {
            if (response.status === 401) {
                kembaliKeLogin("Sesi berakhir. Silakan masuk kembali.");
            }
            let detail = `Server merespons dengan status ${response.status}.`;
            try {
                const errorResponse = await response.json();
                if (typeof errorResponse.detail === "string") {
                    detail = errorResponse.detail;
                }
            } catch (error) {
                console.error("Respons AI tidak valid:", error);
            }
            throw new Error(detail);
        }

        const hasil = await response.json();

        if (typeof hasil.jawaban !== "string") {
            throw new Error("Format jawaban AI tidak valid");
        }

        pesanMemproses.remove();
        tambahPesanAi(hasil.jawaban, "Kasir AI Assistant");
        statusAi.textContent = "";
        ubahStatusKoneksiAi("online", "Online · Siap membantu");
    } catch (error) {
        pesanMemproses.remove();
        const pesanError = error.name === "AbortError"
            ? "Waktu tunggu habis. Periksa layanan AI lalu kirim ulang pertanyaan."
            : error.message === "Failed to fetch"
                ? "Backend atau Ollama tidak dapat dijangkau. Periksa layanan lalu coba lagi."
                : error.message;
        tambahPesanAi(
            pesanError,
            "Kasir AI Assistant"
        );
        statusAi.textContent =
            "Jawaban belum tersedia. Pertanyaan tetap dapat dicoba kembali.";
        if (!inputPertanyaanAi.value) {
            inputPertanyaanAi.value = pertanyaan;
        }
        ubahStatusKoneksiAi("offline", "Tidak tersedia · Periksa koneksi");
        console.error("Gagal menghubungi AI Assistant:", error);
    } finally {
        window.clearTimeout(timeoutId);
        aiSedangMemproses = false;
        tombolKirimAi.disabled = false;
        inputPertanyaanAi.disabled = false;
        chipSaranAi.forEach((chip) => {
            chip.disabled = false;
        });
        inputPertanyaanAi.focus();
    }
}

inputPencarianProduk.addEventListener("input", renderProduk);
inputPencarianProdukAdmin.addEventListener("input", renderProdukAdmin);
tombolCheckout.addEventListener("click", prosesCheckout);
formAiAssistant.addEventListener("submit", kirimPertanyaanAi);
formAiAssistantAdmin.addEventListener("submit", kirimPertanyaanAiAdmin);
formLoginAdmin.addEventListener("submit", masukAdmin);
tombolLogoutAdmin.addEventListener("click", keluarAdmin);
tombolLogoutKasir.addEventListener("click", keluarAdmin);
inputPertanyaanAiAdmin.addEventListener("input", () => {
    aturTinggiTextareaAiAdmin();
    perbaruiTombolKirimAiAdmin();
});
inputPertanyaanAiAdmin.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        if (!tombolKirimAiAdmin.disabled) {
            formAiAssistantAdmin.requestSubmit();
        }
    }
});
document.querySelectorAll("[data-admin-question]").forEach((tombol) => {
    tombol.addEventListener("click", () => {
        if (aiAdminSedangMemproses) {
            return;
        }
        inputPertanyaanAiAdmin.value = tombol.dataset.adminQuestion;
        aturTinggiTextareaAiAdmin();
        perbaruiTombolKirimAiAdmin();
        formAiAssistantAdmin.requestSubmit();
    });
});
tombolSidebarAdmin.addEventListener("click", () => {
    const terbuka = dashboardAdmin.classList.toggle("sidebar-open");
    tombolSidebarAdmin.setAttribute("aria-expanded", String(terbuka));
});
overlaySidebarAdmin.addEventListener("click", () => {
    dashboardAdmin.classList.remove("sidebar-open");
    tombolSidebarAdmin.setAttribute("aria-expanded", "false");
});
document.querySelectorAll("[data-login-role]").forEach((tombol) => {
    tombol.addEventListener("click", () => {
        roleLoginDipilih = tombol.dataset.loginRole;
        judulFormLogin.textContent =
            roleLoginDipilih === "admin" ? "Login Admin" : "Login Kasir";
        pilihanRoleLogin.hidden = true;
        formLoginAdmin.hidden = false;
        statusLogin.textContent = "";
        inputEmailLoginAdmin.focus();
    });
});
tombolRefreshRiwayatKasir.addEventListener("click", muatRiwayatKasir);
tombolRefreshRiwayatAdmin.addEventListener("click", muatRiwayatAdmin);
document.querySelectorAll("[data-kasir-view]").forEach((tombol) => {
    tombol.addEventListener("click", () => {
        pilihPanelKasir(tombol.dataset.kasirView);
    });
});
daftarRiwayatAdmin.addEventListener("click", (event) => {
    const tombol = event.target.closest("button[data-transaksi-id]");
    if (tombol) {
        tampilkanDetailTransaksiAdmin(tombol.dataset.transaksiId);
    }
});
formRekomendasiAdmin.addEventListener("submit", cariRekomendasiAdmin);
tombolMuatAnalisisAdmin.addEventListener("click", muatAnalisisAdmin);
tombolMuatPrediksiAdmin.addEventListener("click", muatPrediksiAdmin);
tombolKembaliLogin.addEventListener("click", () => {
    roleLoginDipilih = "";
    formLoginAdmin.reset();
    formLoginAdmin.hidden = true;
    pilihanRoleLogin.hidden = false;
    statusLogin.textContent = "";
});
formProdukAdmin.addEventListener("submit", simpanProdukAdmin);
tombolBatalEditProdukAdmin.addEventListener(
    "click",
    batalkanEditProdukAdmin
);
daftarProdukAdmin.addEventListener("click", tanganiAksiProdukAdmin);
formStokAdmin.addEventListener("submit", sesuaikanStokAdmin);
formPenggunaAdmin.addEventListener("submit", buatPenggunaAdmin);
daftarPenggunaAdmin.addEventListener("click", tanganiAksiPenggunaAdmin);
tombolRefreshPenggunaAdmin.addEventListener("click", muatPenggunaAdmin);
pencarianPenggunaAdmin.addEventListener("search", muatPenggunaAdmin);
pencarianPenggunaAdmin.addEventListener("change", muatPenggunaAdmin);
formKasirAdmin.addEventListener("submit", buatKasirAdmin);
daftarKasirAdmin.addEventListener("click", tanganiAksiKasirAdmin);
tombolRefreshKasirAdmin.addEventListener("click", muatKasirAdmin);
pencarianKasirAdmin.addEventListener("search", muatKasirAdmin);
pencarianKasirAdmin.addEventListener("change", muatKasirAdmin);
filterStatusKasirAdmin.addEventListener("change", muatKasirAdmin);
filterTransaksiDariAdmin.addEventListener("change", muatRiwayatAdmin);
filterTransaksiSampaiAdmin.addEventListener("change", muatRiwayatAdmin);
filterTransaksiCariAdmin.addEventListener("change", muatRiwayatAdmin);
filterAnalisisDariAdmin.addEventListener("change", muatAnalisisAdmin);
filterAnalisisSampaiAdmin.addEventListener("change", muatAnalisisAdmin);
navigasiAdmin.addEventListener("click", (event) => {
    const tombol = event.target.closest("[data-admin-view]");

    if (!tombol || !navigasiAdmin.contains(tombol)) {
        return;
    }

    const tampilanDipilih = tombol.dataset.adminView;
    dashboardAdmin.classList.toggle(
        "admin-view-dashboard",
        tampilanDipilih === "dashboard"
    );

    navigasiAdmin.querySelectorAll("[data-admin-view]").forEach((item) => {
        if (item === tombol) {
            item.setAttribute("aria-current", "page");
        } else {
            item.removeAttribute("aria-current");
        }
    });

    panelAdmin.forEach((panel) => {
        panel.hidden = panel.dataset.adminPanel !== tampilanDipilih;
    });
    const labelHalaman = tombol.querySelector("span");
    judulHalamanAdmin.textContent = labelHalaman
        ? labelHalaman.textContent.trim()
        : tombol.textContent.trim();
    dashboardAdmin.classList.remove("sidebar-open");
    tombolSidebarAdmin.setAttribute("aria-expanded", "false");
    if (tampilanDipilih === "dashboard") {
        muatAnalisisAdmin();
    } else if (tampilanDipilih === "produk" || tampilanDipilih === "stok") {
        muatProdukAdmin();
    } else if (tampilanDipilih === "transaksi") {
        muatRiwayatAdmin();
    } else if (tampilanDipilih === "analisis") {
        muatAnalisisAdmin();
    } else if (tampilanDipilih === "prediksi") {
        muatPrediksiAdmin();
    } else if (tampilanDipilih === "pengguna") {
        muatPenggunaAdmin();
        muatKasirAdmin();
    }
});
chipSaranAi.forEach((chip) => {
    chip.addEventListener("click", () => {
        if (aiSedangMemproses) {
            return;
        }

        inputPertanyaanAi.value = chip.dataset.question;
        formAiAssistant.requestSubmit();
    });
});
if (csrfTokenAdmin) {
    periksaOtorisasiAdmin();
}
