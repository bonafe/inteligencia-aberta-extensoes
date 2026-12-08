# NossoTreino

Entrada `nossotreino.registros` (`POST` envia, `GET` devolve; requer API 8 do núcleo).

- Um `Registro` por (organização, aluno, tipo, id); **não** são artefatos (não aparecem na busca nem no Agora).
- Medidas e fotos: `confidencial`; o resto: `restrito`. Fotos e o corpo bruto de cada envio ficam no bucket de
  entrada. Envio e leitura geram `AuditLog`.
- `/nossotreino/`: alunos enviados, convites e vínculos. Convida quem enviou o aluno; o convidado aceita; um vê
  o que o outro guardou **daquele aluno**; qualquer lado encerra (o já baixado continua no aparelho).

Registrar o app:

```bash
manage.py oidc_cliente criar --usuario ADMIN --nome NossoTreino --redirect https://app.exemplo/servidor.html \
    --origem https://app.exemplo --entrada nossotreino.registros --ler nossotreino.registros
```

## Limites

Apagar no app não apaga aqui; não há tela para ver treinos, medidas ou fotos (só contagens) nem para apagar os
registros; nada vira alegação; sem política de replicação para estes dados.
