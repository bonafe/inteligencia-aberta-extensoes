//Adaptador: <matriz-saf> é o componente do PlantaTerra (pasta pt/, cópia); aqui só entram os dados.
import { ComProjeto } from '../comum/projeto.js';
import '../pt/js/componentes/matriz_saf.js';
import { calcularMatrizSaf } from '../pt/js/geo/matriz_saf.js';

export default class IaPtSaf extends ComProjeto {
    #safs = [];

    constructor() {
        super({ templateUrl: './ia-pt-saf.html', shadowDom: true }, import.meta.url);
    }

    onLoad() {
        super.onLoad();
        this.rootNode.querySelector('#saf').addEventListener('change', evento => this.#desenhar(Number(evento.target.value)));
        this.rootNode.querySelector('matriz-saf').addEventListener('metro-tocado', ({ detail }) => this.#descrever(detail));
    }

    async mostrar(dados) {
        await customElements.whenDefined('matriz-saf');
        this.#safs = dados.safs ?? [];
        const escolha = this.rootNode.querySelector('#saf');
        escolha.replaceChildren(...this.#safs.map(({ saf }, i) => new Option(saf.nome, i)));
        escolha.hidden = this.#safs.length === 0;
        this.#desenhar(0);
    }

    #desenhar(indice) {
        const matriz = this.rootNode.querySelector('matriz-saf');
        customElements.upgrade(matriz);
        this.rootNode.querySelector('#metro').textContent = this.#safs.length ? '' : 'Este projeto não tem SAF.';
        const linhas = this.#safs[indice]?.linhas ?? [];
        this.plantas = new Map(linhas.map(({ linha, plantas }) => [linha.id, plantas]));
        if (!linhas.length) { matriz.limpar(); return; }
        matriz.definir({ matriz: calcularMatrizSaf(linhas.map(l => l.linha)), plantasPorLinha: this.plantas });
    }

    #descrever({ linhaId, indiceMetro }) {
        this.rootNode.querySelector('matriz-saf').selecionar(`${linhaId}|${indiceMetro}`);
        const plantas = (this.plantas.get(linhaId) ?? []).filter(p => p.indice_metro === indiceMetro);
        this.rootNode.querySelector('#metro').textContent = `Metro ${indiceMetro}: ` +
            (plantas.map(p => p.especie + (p.quantidade ? ` (${p.quantidade})` : '')).join(', ') || 'nada plantado');
    }
}
