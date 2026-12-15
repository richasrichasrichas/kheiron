# Kheiron no modo web, em qualquer máquina com Docker ou Podman.
FROM debian:trixie-slim

# O app importa o GTK mesmo servindo só a página; não precisa de tela.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 librsvg2-common poppler-utils tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 1000 --create-home --home-dir /dados kheiron

WORKDIR /opt/kheiron
COPY bin/ bin/
COPY web/ web/
COPY dados/ dados/
COPY icones/ icones/
COPY modulos/ modulos/

ENV HOME=/dados LANG=C.UTF-8 TZ=America/Sao_Paulo PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER kheiron
VOLUME /dados
EXPOSE 8765
CMD ["python3", "bin/kheiron", "--web", "--host", "0.0.0.0"]
