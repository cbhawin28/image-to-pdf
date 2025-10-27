from flask import Flask, render_template, request, send_file, abort
from PIL import Image
import io, zipfile, datetime

app = Flask(__name__)

ALLOWED_EXT = {"jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"}


def allowed(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def image_file_to_rgb_pil(file_storage):
    data = file_storage.read()
    file_storage.seek(0)
    img = Image.open(io.BytesIO(data))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    elif img.mode != "RGB":
        img = img.convert("RGB")
    return img


def pil_to_pdf_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=300.0)
    buf.seek(0)
    return buf.read()


def images_to_combined_pdf_bytes(img_list):
    first = img_list[0]
    rest = img_list[1:]
    out = io.BytesIO()
    first.save(out, format="PDF", resolution=300.0, save_all=True, append_images=rest)
    out.seek(0)
    return out.read()


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/process", methods=["POST"])
def process():
    files = request.files.getlist("images")
    if not files:
        abort(400, description="No images uploaded.")

    imgs_fs = [f for f in files if f and allowed(f.filename)]
    if not imgs_fs:
        abort(400, description="Unsupported or empty files.")

    pil_images = []
    for f in imgs_fs:
        try:
            img = image_file_to_rgb_pil(f)
            pil_images.append(img)
        except Exception:
            abort(400, description=f"Unable to read image: {f.filename}")

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    if len(pil_images) == 1:
        pdf_bytes = pil_to_pdf_bytes(pil_images[0])
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"image_to_pdf_{ts}.pdf",
        )
    else:
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            combined_pdf = images_to_combined_pdf_bytes(pil_images)
            zf.writestr("combined.pdf", combined_pdf)

            for idx, img in enumerate(pil_images, start=1):
                pdf_b = pil_to_pdf_bytes(img)
                zf.writestr(f"page_{idx}.pdf", pdf_b)

        zip_buf.seek(0)
        return send_file(
            zip_buf,
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"images_to_pdf_{ts}.zip",
        )


if __name__ == "__main__":
    app.run(debug=True)
