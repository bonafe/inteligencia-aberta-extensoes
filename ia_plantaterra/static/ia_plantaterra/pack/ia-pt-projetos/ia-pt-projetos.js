import { AgoraComponent } from '/static/agora/core/components/agora_component.js';

export default class IaPtProjetos extends AgoraComponent {
    constructor() {
        super({ templateUrl: './ia-pt-projetos.html', shadowDom: true }, import.meta.url);
    }

    onLoad() { super.onLoad(); this.#carregar(); }

    async #carregar() {
        const status = this.rootNode.querySelector('#status');
        const lista = this.rootNode.querySelector('#lista');
        try {
            const dados = await this.domain.get('/plantaterra/projetos/');
            status.textContent = dados.results.length ? (dados.offline ? 'sem conexão: cópia local' : '') : 'Nenhum projeto importado.';
            lista.replaceChildren(...dados.results.map(projeto => {
                const botao = document.createElement('button');
                botao.type = 'button';
                botao.textContent = projeto.label;
                botao.style.cssText = 'display:block;width:calc(100% - 16px);margin:4px 8px;text-align:left';
                botao.setAttribute('aria-pressed', String(this.config.entity === projeto.id));
                botao.addEventListener('click', () => this.#escolher(projeto));
                return botao;
            }));
            const atual = dados.results.find(p => p.id === this.config.entity);
            if (atual) this.emit('selected', atual);          //as saídas são estado derivado: reemite ao carregar
        } catch (error) {
            status.className = 'error';
            status.textContent = `Não foi possível carregar: ${error.message}`;
        }
    }

    #escolher(projeto) {
        try { this.setConfig({ entity: projeto.id }); } catch { /* papel de leitura */ }
        for (const botao of this.rootNode.querySelectorAll('#lista button')) {
            botao.setAttribute('aria-pressed', String(botao.textContent === projeto.label));
        }
        this.emit('selected', projeto);
    }
}
