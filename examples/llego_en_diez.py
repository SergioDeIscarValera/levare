"""Llego en diez: a sung surf rock song in Spanish. Original lyrics."""

from levare.sing import sing

LYRICS = """[Intro - twangy guitar riff]

[Verse 1]
Suena el teléfono a las ocho y diez
hay un problema y no hay después
dejo la taza, cojo el abrigo
quien tiene prisa viene conmigo

[Verse 2]
Una libreta, un traje gris
nadie pregunta de dónde salí
cuento las horas, miro el reloj
lo que está roto lo arreglo yo

[Pre-Chorus]
No me des vueltas, no me des flores
dame la calle y dame los nombres

[Chorus]
Llego en diez, llego en diez
aunque la noche se ponga al revés
llego en diez, llego en diez
tú abre la puerta, yo haré lo que sé

[Guitar Solo]

[Verse 3]
Café con leche, mucho azúcar
nadie se mueve, nadie se asusta
primero el suelo, luego el cristal
y aquí esta noche no hubo final

[Chorus]
Llego en diez, llego en diez
aunque la noche se ponga al revés
llego en diez, llego en diez
tú abre la puerta, yo haré lo que sé

[Outro - twangy guitar, big ending]"""

if __name__ == "__main__":
    sing(
        "out/llego-en-diez",
        "Spanish surf rock with a noir film mood, twangy electric guitar with spring reverb, tight live "
        "drums, warm electric bass, vintage organ, brass stabs in the chorus, male baritone lead vocal, "
        "confident and dry, very clear diction, catchy sung chorus with backing vocals, modern "
        "professional studio mix, wide stereo, punchy",
        LYRICS,
        language="es",
        seconds=165,
        bpm=150,
        key="E minor",
        takes=2,
        seed=21,
        genre="rock",
        lufs=-12,
    )
