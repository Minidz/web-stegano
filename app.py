import io
from pathlib import Path
from typing import Union

import gradio as gr
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from gradio import mount_gradio_app

from steganography import decode_message_from_image, encode_message_into_image

app = FastAPI(
    title="Steganography Demo API",
    description="Upload an image to encode a secret message or decode a hidden message from an image.",
)


@app.post("/encode")
async def encode(cover_image: UploadFile = File(...), message: str = Form(...)):
    if cover_image.content_type not in {"image/png", "image/jpeg", "image/jpg"}:
        raise HTTPException(
            status_code=400,
            detail="Upload a PNG or JPEG image file for cover image.",
        )

    image_bytes = await cover_image.read()
    try:
        stego_bytes = encode_message_into_image(image_bytes, message)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return StreamingResponse(
        io.BytesIO(stego_bytes),
        media_type="image/png",
        headers={"Content-Disposition": "attachment; filename=stego.png"},
    )


@app.post("/decode")
async def decode(stego_image: UploadFile = File(...)):
    if stego_image.content_type not in {"image/png", "image/jpeg", "image/jpg"}:
        raise HTTPException(
            status_code=400,
            detail="Upload a PNG or JPEG image file for stego image.",
        )

    image_bytes = await stego_image.read()
    try:
        message = decode_message_from_image(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return JSONResponse({"message": message})


def _read_bytes_from_input(file: Union[str, object]) -> bytes:
    if file is None:
        raise ValueError("No file provided")
    if isinstance(file, str):
        return Path(file).read_bytes()
    if hasattr(file, "name"):
        return Path(file.name).read_bytes()
    raise ValueError("Unsupported file input format")


def _gradio_encode(file, message):
    image_bytes = _read_bytes_from_input(file)
    stego_bytes = encode_message_into_image(image_bytes, message)
    temp_path = Path("stego_output.png")
    temp_path.write_bytes(stego_bytes)
    return str(temp_path)


def _gradio_decode(file):
    image_bytes = _read_bytes_from_input(file)
    return decode_message_from_image(image_bytes)


demo = gr.Blocks()
with demo:
    gr.Markdown("# Steganography Demo UI")
    gr.Markdown("Upload a cover image to hide text, or upload a stego image to decode hidden text.")

    with gr.Tab("Encode"):
        cover_input = gr.Image(type="filepath", label="Cover Image")
        message_input = gr.Textbox(label="Secret message", lines=4, placeholder="Enter text to hide")
        encode_button = gr.Button("Encode")
        stego_output = gr.File(label="Download stego image")
        encode_button.click(_gradio_encode, [cover_input, message_input], stego_output)

    with gr.Tab("Decode"):
        stego_input = gr.Image(type="filepath", label="Stego Image")
        decode_button = gr.Button("Decode")
        decoded_output = gr.Textbox(label="Hidden message")
        decode_button.click(_gradio_decode, stego_input, decoded_output)


mount_gradio_app(app, demo, path="/")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=7860)
