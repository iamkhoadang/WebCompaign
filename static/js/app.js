const commentsList = document.getElementById('comments-list');

if (commentsList) {
  const campaignId = commentsList.dataset.campaignId || 'sea-01';
  const canDelete = commentsList.dataset.canDelete === 'true';

  const loadComments = () => fetch(`/api/comments?campaign_id=${encodeURIComponent(campaignId)}`)
    .then(response => response.json())
    .then(data => {
      const comments = data.comments || [];
      commentsList.innerHTML = comments.length
        ? comments.map(comment => renderComment(comment, canDelete)).join('')
        : 'Chưa có bình luận đã lưu.';
    })
    .catch(() => { commentsList.textContent = 'Không thể tải bình luận.'; });

  commentsList.addEventListener('click', async event => {
    const button = event.target.closest('.delete-comment');
    if (!button || !canDelete) return;
    if (!window.confirm('Bạn có chắc muốn xoá lệnh hoặc kết quả này trên GitHub?')) return;

    button.disabled = true;
    try {
      const response = await fetch(`/api/comments/${button.dataset.commentId}`, {method: 'DELETE'});
      const data = await response.json();
      if (!data.success) throw new Error(data.message);
      await loadComments();
    } catch (error) {
      window.alert(error.message || 'Không thể xoá bình luận.');
      button.disabled = false;
    }
  });

  loadComments();
}

function renderComment(comment, canDelete) {
  const label = comment.message_type === 'question' ? 'Câu hỏi' : 'Câu trả lời';
  const deletable = canDelete && Number.isInteger(Number(comment.id));
  const deleteButton = deletable
    ? `<button class="delete-comment" type="button" data-comment-id="${Number(comment.id)}">Xoá</button>`
    : '';
  return `<article class="comment ${comment.message_type || ''}"><div class="comment-head"><strong>${escapeHtml(comment.author)}</strong>${comment.message_type ? `<span class="message-type ${comment.message_type}">${label}</span>` : ''}${deleteButton}</div><p>${escapeHtml(comment.body)}</p></article>`;
}

const syncButton = document.getElementById('sync-button');
if (syncButton) syncButton.addEventListener('click', async () => {
  syncButton.disabled = true;
  syncButton.textContent = 'Đang đồng bộ…';
  try {
    const response = await fetch('/api/sync', {method: 'POST'});
    const data = await response.json();
    document.getElementById('sync-result').innerHTML = `<div class="alert ${data.success ? 'success' : 'error'}">${escapeHtml(data.message)}</div>`;
  } finally {
    syncButton.disabled = false;
    syncButton.textContent = 'Đồng bộ chiến dịch mới';
  }
});

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value || '';
  return div.innerHTML;
}
