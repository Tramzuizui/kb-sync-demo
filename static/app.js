const form = document.querySelector('#ask-form');
const question = document.querySelector('#question');
const askButton = document.querySelector('#ask-button');
const example = document.querySelector('#example');
const status = document.querySelector('#status');
const result = document.querySelector('#result');
const answer = document.querySelector('#answer');
const sources = document.querySelector('#sources');
const sourceLinks = document.querySelector('#source-links');

function appendText(element, text) {
    for (const [index, chunk] of text.split(/\*\*(.+?)\*\*/g).entries()) {
        if (index % 2 === 0) {
            element.append(chunk);
        } else {
            const strong = document.createElement('strong');
            strong.textContent = chunk;
            element.append(strong);
        }
    }
}

function showAnswer(text) {
    answer.replaceChildren();
    let group;
    let groupType;
    for (const line of text.split('\n')) {
        const trimmed = line.trim();
        if (!trimmed) {
            group = null;
            continue;
        }
        const bullet = trimmed.match(/^([-*]|\d+[.)])\s+(.+)$/);
        if (bullet) {
            const type = /^\d/.test(bullet[1]) ? 'ol' : 'ul';
            if (!group || type !== groupType) {
                group = document.createElement(type);
                groupType = type;
                answer.append(group);
            }
            const item = document.createElement('li');
            appendText(item, bullet[2]);
            group.append(item);
            continue;
        }
        group = null;
        const paragraph = document.createElement('p');
        appendText(paragraph, trimmed.replace(/^#{1,6}\s+/, ''));
        answer.append(paragraph);
    }
}

example.addEventListener('click', () => {
    question.value = example.textContent.trim().replace(/^↳\s*/, '');
    form.requestSubmit();
});

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const text = question.value.trim();
    if (!text || askButton.disabled) return;

    askButton.disabled = example.disabled = true;
    result.hidden = true;
    status.hidden = false;
    status.classList.remove('error');
    status.textContent = 'Searching the Help Center…';

    try {
        const response = await fetch('/api/ask', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({question: text}),
        });
        const data = await response.json().catch(() => null);
        if (!response.ok || !data) {
            throw new Error(data?.error || 'Could not reach OptiBot. Try again.');
        }

        document.querySelector('#asked').textContent = text;
        showAnswer(data.answer);
        sourceLinks.replaceChildren();
        for (const url of data.sources) {
            const item = document.createElement('li');
            const link = document.createElement('a');
            link.href = url;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            const slug = url.split('/').at(-1).replace(/^\d+-?/, '').replaceAll('-', ' ');
            link.textContent = data.source_titles?.[url] || slug || url;
            item.append(link);
            sourceLinks.append(item);
        }
        sources.hidden = !data.sources.length;
        status.hidden = true;
        result.hidden = false;
        document.querySelector('#answer-title').focus();
    } catch (error) {
        status.classList.add('error');
        status.textContent = error.message;
    } finally {
        askButton.disabled = example.disabled = false;
    }
});
