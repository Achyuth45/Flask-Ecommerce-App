from xhtml2pdf import pisa
from io import BytesIO

def generate_pdf(html):

    pdf = BytesIO()

    pisa.CreatePDF(
        html,
        dest=pdf
    )

    return pdf