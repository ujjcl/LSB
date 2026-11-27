# LSB Text Steganography Web App

![Python](https://img.shields.io/badge/Python-3-blue)
![Flask](https://img.shields.io/badge/Flask-Web_App-green)
![Cryptography](https://img.shields.io/badge/Encryption-Fernet-orange)

A modest Flask web application (built as a cybersecurity graduation project) for hiding encrypted text inside images using Least Significant Bit (LSB) steganography. Before embedding, the message is encrypted with Python's `Fernet` (`AES-128-CBC` + `HMAC-SHA256`), and bits are distributed across pixels in a key-seeded pseudorandom order.

The web interface is in Arabic.

> **Note:** The `LSBProject` directory contains the final version of the project.

---

## Live Demo

[https://lsb-tjxx.onrender.com](https://lsb-tjxx.onrender.com)

> **Note:** Hosted on a free tier, so the server may sleep when idle and take around a minute to wake up.

---

## Features

- **Text Embedding & Extraction:** Hide a typed message or a `.txt` file inside an image (`PNG`, `JPG`, `JPEG`, or `BMP`, up to 16 MB) and save the output as a lossless `PNG`.
- **Fernet Encryption:** Encrypts the text with `cryptography.fernet` (AES-128 in CBC mode with HMAC-SHA256 authentication) before embedding.
- **Key-Seeded Pixel Ordering:** Uses a seed derived from `SHA-256(key)` with NumPy's `permutation` to scatter bits across pixels instead of writing them strictly sequentially.
- **Basic Image Metrics:** Displays `PSNR` and `MSE` comparing the original and stego images, along with output format, resolution, and file size.
- **Key Generation & Local Storage:** Generates compatible 44-character keys directly on the main page (`/api/generate_key`), with optional saving, labeling, searching, and deletion in a local SQLite database (`/key`, `/manage_keys`).
- **Share Page & Auto-Cleanup:** Provides a share page (`/share`) with a direct link and QR code. Uploaded and generated files are automatically deleted after 24 hours (excluding the demo image).
- **Demo & Guide Pages:** Includes a ready-to-try decryption sample (`/test`), a visual walkthrough of the steps (`/about`), and usage instructions (`/instructions`).

---

## How It Works

1. **Encryption:** The UTF-8 text is encrypted with `Fernet(key)` (a 32-byte key Base64-encoded to 44 characters — 128 bits for AES encryption and 128 bits for HMAC signing).
2. **Binary Conversion:** The ciphertext bytes are converted to a bit string with a 16-bit end marker (`1111111111111110`) appended.
3. **Pixel Ordering:** An integer seed is computed as `int(SHA256(key), 16) % 10^8` and passed to `numpy.random.permutation` to order the pixels.
4. **LSB Embedding:** Up to 3 bits per pixel are written into the least significant bit of the `R`, `G`, and `B` channels, and the resulting image is saved as a lossless `PNG`.
5. **Extraction:** Given the unaltered `PNG` and the same key, the app regenerates the pixel sequence, reads LSBs until the end marker, and decrypts the bytes with `Fernet`.

---

## Limitations & Notes

This is an educational project and is **not** intended for sensitive or production security use:

- **Steganalysis:** Standard LSB replacement — even with shuffled pixel positions — can still be detected by statistical steganalysis techniques.
- **Non-cryptographic pixel shuffling:** Pixel positions use `SHA-256(key) % 10^8` (~26.5-bit seed space) with NumPy's default Mersenne Twister PRNG. This only avoids sequential placement; message confidentiality relies on Fernet encryption.
- **Lossless image required:** Re-saving, resizing, or compressing the output `PNG` (such as converting to JPEG or sharing through platforms that re-encode images) will corrupt the hidden data.
- **Key format & local storage:** Input validation accepts only `[A-Za-z0-9+/=]`, so the built-in generator skips keys containing `-` or `_` (external Fernet keys containing those characters are rejected). Keys optionally saved via `/key` are stored in plaintext in a local SQLite file (`keys.db`) without authentication.
- **Performance & capacity:** Embedding and extraction run in pure Python pixel loops, so large images take noticeably longer. There is no upfront capacity check, so messages exceeding the image's capacity (~3 bits per pixel) will fail to extract.

---

## Running Locally

### Prerequisites

- Python 3
- `pip`

### Setup

1. Clone the repository and open the final version folder (`LSBProject`):
   ```bash
   git clone https://github.com/ujjcl/LSB.git
   cd LSB/LSBProject
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install Flask-SQLAlchemy
   ```
   *(Note: `app.py` imports `Flask-SQLAlchemy`, which is currently not listed in `requirements.txt`.)*

3. Start the application:
   ```bash
   python app.py
   ```

4. Open in your browser:
   ```
   http://127.0.0.1:5000
   ```

---

## Usage

- **Encrypt & Hide:** Open `/`, upload a cover image, type a message (or upload a `.txt` file), click the key generation button (or paste a compatible key), and submit. Download the resulting `PNG` without compressing it.
- **Extract & Decrypt:** Switch to the decrypt tab on `/`, upload the stego `PNG`, enter the exact same key, and extract the text.
- **Quick Demo:** Visit `/test` to download a pre-made sample image and copy its key to test decryption directly.

---

## Screenshots

### Version 2.5
![Version 2.5 Screenshot](https://github.com/user-attachments/assets/35562bca-fcee-457c-bee3-31994b610779)

<details>
<summary>Earlier versions (1.0 – 2.4)</summary>

#### 1.0 (Basic LSB)
![Version 1.0 Screenshot](https://github.com/user-attachments/assets/d0c3fe4a-6435-4cec-8f5b-19330e3e87bc)

#### 2.0 (LSB with Fernet Encryption and Randomized Pixel Order)
![Version 2.0 Screenshot 1](https://github.com/user-attachments/assets/0151aca7-078c-4b7f-982b-0f290fe9c5b3)  
![Version 2.0 Screenshot 2](https://github.com/user-attachments/assets/d57e7010-bca3-4373-b7d3-71a70804a9f6)  
![Version 2.0 Screenshot 3](https://github.com/user-attachments/assets/b3e970f8-a6e6-450f-a5d7-fb3964af29cd)

#### 2.1
![Version 2.1 Screenshot 1](https://github.com/user-attachments/assets/79946296-0e78-4e8e-a7ba-14e015599bfa)  
![Version 2.1 Screenshot 2](https://github.com/user-attachments/assets/350c216f-ff66-4ca7-8028-5889435219b8)  
![Version 2.1 Screenshot 3](https://github.com/user-attachments/assets/b391e985-c14e-42b0-82f3-80bfd8c0a00a)

#### 2.2
![Version 2.2 Screenshot 1](https://github.com/user-attachments/assets/06899bdb-e130-4a81-aad3-0debd8fbca4d)  
![Version 2.2 Screenshot 2](https://github.com/user-attachments/assets/fe5a6424-e502-471b-9502-8a8735df2be6)  
![Version 2.2 Screenshot 3](https://github.com/user-attachments/assets/a086dd4c-a07c-4ec9-b2c9-902000c36092)  
![Version 2.2 Screenshot 4](https://github.com/user-attachments/assets/93ee2654-36aa-4751-85d4-f789120a88f6)

#### 2.2.1
![Version 2.2.1 Screenshot 1](https://github.com/user-attachments/assets/e8d8d18b-44b6-45a6-822c-6040d818fa87)  
![Version 2.2.1 Screenshot 2](https://github.com/user-attachments/assets/11a58c4a-330c-401f-9c97-7f0126a8dbc6)  
![Version 2.2.1 Screenshot 3](https://github.com/user-attachments/assets/fe8008fa-67db-4da7-a46b-0997fda8389e)

#### 2.4
![Version 2.4 Desktop Screenshot](https://github.com/user-attachments/assets/9ba6f5d6-761e-4721-bb30-0585a6f0f07b)

</details>
