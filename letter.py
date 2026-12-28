"""По желанию использует локальное изображение шапки на белом фоне."""

from reportlab.lib.pagesizes import A4


def letterhead(canvas, root):
    width, height = A4
    header = root / "header.png"
    canvas.saveState()
    if header.is_file():
        canvas.drawImage(
            str(header),
            42,
            height - 82,
            width - 84,
            66,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
    else:
        canvas.setFont("AB", 20)
        canvas.drawString(42, height - 58, "TROYA")
        canvas.setLineWidth(1)
        canvas.line(42, height - 77, width - 42, height - 77)
    canvas.restoreState()
