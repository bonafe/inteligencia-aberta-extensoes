//Adaptador: <mapa-projeto> é o componente do PlantaTerra (pasta pt/, cópia); aqui só entram os dados.
import { ComProjeto } from '../comum/projeto.js';
import { gerarCurvasDeNivel } from '../pt/js/geo/curvas_de_nivel.js';
import { consolidarPontosDoProjeto } from '../pt/js/dominio/nivelamento.js';

let carregandoOl;
function carregarOpenLayers() {          //OpenLayers é um script global; carrega uma vez por página
    return carregandoOl ??= new Promise((resolve, reject) => {
        if (window.ol) return resolve();
        const script = document.createElement('script');
        script.src = new URL('../pt/vendor/openlayers/ol.js', import.meta.url);
        script.onload = () => resolve();
        script.onerror = () => { carregandoOl = undefined; reject(new Error('OpenLayers não carregou')); };
        document.head.append(script);
    });
}

export default class IaPtMapa extends ComProjeto {
    #observador = null;

    constructor() {
        super({ templateUrl: './ia-pt-mapa.html', shadowDom: true }, import.meta.url);
    }

    onLoad() {
        super.onLoad();
        const botao = this.rootNode.querySelector('#fundo');
        carregarOpenLayers().then(() => import('../pt/js/componentes/mapa_projeto.js')).catch(e => this.avisar(e.message, true));
        botao.addEventListener('click', () => {
            const ligar = botao.getAttribute('aria-pressed') !== 'true';
            botao.setAttribute('aria-pressed', String(ligar));
            this.#mapa.mostrarFundo?.(ligar);          //antes de haver projeto o componente ainda não existe
        });
    }

    get #mapa() { return this.rootNode.querySelector('mapa-projeto'); }

    async mostrar(dados) {
        await carregarOpenLayers();
        //O componente usa o `ol` global assim que é registrado: só pode ser importado depois dele
        await import('../pt/js/componentes/mapa_projeto.js');
        const mapa = this.#mapa;
        customElements.upgrade(mapa);
        this.#observador ??= (() => {
            const o = new ResizeObserver(() => mapa.invalidarTamanho());
            o.observe(mapa);
            return o;
        })();
        const estacoes = dados.estacoes ?? [];
        const trilhas = (dados.trilhas ?? []).filter(t => t.visivel !== false);
        mapa.definirElementosContexto(dados.elementos_contexto ?? []);
        mapa.definirPerimetros(trilhas);
        mapa.definirEstacoesELeituras(estacoes);
        const pontos = consolidarPontosDoProjeto(estacoes);
        const ativa = (dados.trilhas ?? []).find(t => t.ativo);
        mapa.definirIsolinhas(pontos.length >= 3 ? gerarCurvasDeNivel(pontos, ativa?.poligono ?? null).isolinhas : []);
        mapa.definirLinhasSaf((dados.safs ?? []).map(({ saf, linhas }) => ({ saf, linhas: linhas.map(l => l.linha) })));
        mapa.invalidarTamanho();
        mapa.ajustarZoomParaConteudo();
    }

    onDispose() { this.#observador?.disconnect(); }
}
