# Ajustes de áudio legados — preservados, inativos

Arquivos JSON preservados byte a byte como registro; não são carregados pelo montador.

Motivo: os patches de `js/core/audio.js` e `js/main.js` foram criados para a API antiga. Na cópia recebida, o áudio foi redesenhado com `AudioDirector`/`BancoDeAmostras`; o ponto `game.audio.preparar()` do patch antigo de `main.js` não corresponde à integração recebida. Aplicá-los diretamente não é seguro. Não foram retargeteados nem incorporados ao pacote. Os arquivos JS de áudio recebidos permanecem íntegros no pacote (exceto a mudança separada de perfil em `build-profile.js`).
