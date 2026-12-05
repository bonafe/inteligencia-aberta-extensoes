//O que os adaptadores têm em comum: o projeto chega pela porta "entity", fica gravado na configuração do
//componente (todos veem o mesmo) e é lido com a permissão de quem olha. O documento guarda só o id.
import { AgoraComponent } from '/static/agora/core/components/agora_component.js';

export class ComProjeto extends AgoraComponent {
    #entrada = null;
    #rodada = 0;
    #mostrado;

    onLoad() { super.onLoad(); this.carregar(); }
    onConfig() { this.carregar(); }
    onInput(porta, valor) {
        if (porta !== 'entity') return;
        this.#entrada = valor?.id && valor.kind === 'plantaterra.projeto' ? valor : null;
        if (this.#entrada && this.config.entity !== this.#entrada.id) {
            try { this.setConfig({ entity: this.#entrada.id }); } catch { /* papel de leitura */ }
        }
        this.carregar();
    }

    avisar(texto, erro = false) {
        const status = this.rootNode.querySelector('#status');
        status.textContent = texto;
        status.className = erro ? 'error' : '';
    }

    async carregar() {
        if (!this.loaded) return;
        const id = this.#entrada?.id || this.config.entity || null;
        if (id === this.#mostrado) return;
        this.#mostrado = id;
        const rodada = ++this.#rodada;
        if (!id) { this.avisar('Ligue a um componente "Projetos do PlantaTerra".'); return; }
        this.avisar('Carregando…');
        try {
            const projeto = await this.domain.get(`/plantaterra/projetos/${id}/`);
            if (rodada !== this.#rodada) return;
            this.avisar(projeto.offline ? `${projeto.label} — sem conexão: cópia local` : projeto.label);
            await this.mostrar(projeto.dados);
        } catch (error) {
            if (rodada !== this.#rodada) return;
            this.#mostrado = undefined;
            this.avisar(`Não foi possível carregar: ${error.message}`, true);
        }
    }

    //Sobrescrito por cada adaptador.
    mostrar() {}
}
