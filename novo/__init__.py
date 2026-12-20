"""Pracinha novo (bot): cérebro, grade fixa, fila e publicação.

Dois leitores, uma casa:

- O Muse (a IA que opera pelo celular) entra por /muse/ferramentas:
  o manifesto em extensao.py é o manual dele — ele pensa, escolhe e
  aprova; o trabalho pesado roda aqui e no motor, sem gastar token
  dele com vídeo.
- O instalador (agente de IA em outro computador, ou humano) entra
  por config.py (variáveis e onde conseguir cada chave), servidor.py
  (o que sobe e como vigia) e pelos repos irmãos: pracinha-cortes é
  o motor. Deploy é automático pelo vigia; configuração é .env.
"""
