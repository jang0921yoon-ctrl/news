document.addEventListener('DOMContentLoaded', () => {
    // 구독하기 버튼 이벤트 리스너
    const subscribeBtn = document.getElementById('subscribe-keywords-btn');
    if (subscribeBtn) {
        subscribeBtn.addEventListener('click', async () => {
            // 로그인 상태가 아니면 회원가입 안내
            if (!window.isLoggedIn) {
                alert('로그인 후 구독이 가능합니다.');
                return;
            }
            // 선택된 키워드 수집
            const chips = document.querySelectorAll('.keyword-chip');
            const keywords = Array.from(chips).map(chip => chip.dataset.keyword);
            if (keywords.length === 0) {
                alert('구독할 키워드를 선택하세요!');
                return;
            }
            // 서버에 구독 키워드 업데이트 요청
            const res = await fetch('/update_keywords', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ keywords })
            });
            const result = await res.json();
            if (result.status === 'success') {
                alert('구독 키워드가 저장되었습니다!');
                window.location.reload();
            } else {
                alert(result.message || '구독 실패');
            }
        });
    }
    const defaultKeywords = document.querySelectorAll('input[name="default_keyword"]');
    const keywordInput = document.getElementById('keywordInput');
    const addKeywordBtn = document.getElementById('addKeywordBtn');
    const keywordList = document.getElementById('keywordList');
    
    // 버튼 및 결과 영역
    const searchBtn = document.getElementById('searchBtn');
    const goToSubscribeBtn = document.getElementById('goToSubscribeBtn');
    const searchResults = document.getElementById('searchResults');
    
    let selectedKeywords = new Set();

    // 초기 키워드 로드
    defaultKeywords.forEach(checkbox => {
        if (checkbox.checked) {
            selectedKeywords.add(checkbox.value);
        }
    });
    updateKeywordList();

    // 기본 키워드 체크박스 이벤트 리스너
    defaultKeywords.forEach(checkbox => {
        checkbox.addEventListener('change', (e) => {
            const keyword = e.target.value;
            if (e.target.checked) {
                selectedKeywords.add(keyword);
            } else {
                selectedKeywords.delete(keyword);
            }
            updateKeywordList();
        });
    });

    // 키워드 추가 버튼 이벤트 리스너
    addKeywordBtn.addEventListener('click', addKeyword);
    keywordInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            addKeyword();
        }
    });

    // 키워드 추가 함수
    function addKeyword() {
        const keyword = keywordInput.value.trim();
        if (keyword && !selectedKeywords.has(keyword)) {
            selectedKeywords.add(keyword);
            keywordInput.value = ''; // 입력 필드 초기화
            updateKeywordList();
        } else if (selectedKeywords.has(keyword)) {
            alert(`이미 추가된 키워드입니다: ${keyword}`);
        }
    }

    // 키워드 제거 함수
    function removeKeyword(keyword) {
        selectedKeywords.delete(keyword);
        // 기본 키워드 체크박스 상태 업데이트
        defaultKeywords.forEach(checkbox => {
            if (checkbox.value === keyword) {
                checkbox.checked = false;
            }
        });
        updateKeywordList();
    }

    // 선택된 키워드 목록 업데이트
    function updateKeywordList() {
        keywordList.innerHTML = '';
        selectedKeywords.forEach(keyword => {
            const span = document.createElement('span');
            span.className = 'keyword-tag';
            span.textContent = keyword;
            
            const removeBtn = document.createElement('button');
            removeBtn.className = 'remove-btn';
            removeBtn.textContent = 'x';
            removeBtn.onclick = () => removeKeyword(keyword);
            
            span.appendChild(removeBtn);
            keywordList.appendChild(span);
        });
    }

    // --------------------------------------------------
    // 키워드 검색 버튼 클릭 이벤트
    // --------------------------------------------------
    searchBtn.addEventListener('click', () => {
        if (selectedKeywords.size === 0) {
            alert('하나 이상의 키워드를 선택해주세요!');
            return;
        }

        const keywordsArray = Array.from(selectedKeywords);
        searchResults.innerHTML = '<p>뉴스 기사를 검색 중입니다... 잠시만 기다려주세요.</p>'; // 로딩 메시지 표시
        
        // 백엔드의 '/search_news' 엔드포인트로 데이터 전송
        fetch('/search_news', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ keywords: keywordsArray })
        })
        .then(response => {
            if (!response.ok) {
                throw new Error('네트워크 오류 또는 서버 오류가 발생했습니다.');
            }
            return response.json();
        })
        .then(data => {
            if (data.status === 'success') {
                displayResults(data.results); // 검색 결과를 페이지에 표시하는 함수 호출
            } else {
                searchResults.innerHTML = `<p style="color: red;">검색 실패: ${data.message}</p>`;
            }
        })
        .catch(error => {
            console.error('Error:', error);
            searchResults.innerHTML = `<p style="color: red;">[통신 오류] 서버와 연결할 수 없습니다. 서버가 실행 중인지 확인해주세요.</p>`;
        });
    });

    // 검색 결과를 페이지에 표시하는 함수
    function displayResults(results) {
        searchResults.innerHTML = '';
        
        let htmlContent = '';
        let totalCount = 0;

        for (const keyword in results) {
            const articles = results[keyword];
            totalCount += articles.length;

            if (articles.length > 0) {
                htmlContent += `<div class="keyword-result-box">`;
                htmlContent += `<h3>[${keyword}] 관련 최신 뉴스 (${articles.length}건)</h3>`;
                htmlContent += '<ul>';
                articles.forEach(article => {
                    htmlContent += `<li><a href="${article.link}" target="_blank">${article.title}</a></li>`;
                });
                htmlContent += '</ul>';
                htmlContent += `</div>`;
            } else {
                htmlContent += `<p style="color: gray;">[${keyword}]에 대한 최신 뉴스를 찾을 수 없습니다.</p>`;
            }
        }

        if (totalCount === 0) {
            searchResults.innerHTML = '<p>선택하신 모든 키워드에 대한 최신 뉴스를 찾지 못했습니다.</p>';
        } else {
            searchResults.innerHTML = htmlContent;
        }
    }

    // 이메일 구독하기 버튼 클릭 이벤트
    goToSubscribeBtn.addEventListener('click', () => {
        alert('다음 단계에서는 이메일 구독을 위한 회원가입 페이지를 구현합니다!');
        // 실제 서비스에서는 여기에 회원가입 페이지로 리다이렉트하는 코드를 작성합니다.
    });

});