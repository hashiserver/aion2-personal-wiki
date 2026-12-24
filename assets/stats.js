const calculator = document.querySelector('.stat-calc');
const numberFormat = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 2 });

function readValue(id) {
  const input = document.getElementById(id);
  return input.validity.valid ? input.valueAsNumber : NaN;
}

function updateBonuses() {
  const precision = readValue('precision');
  const might = readValue('might');
  document.getElementById('bonus').value = Number.isFinite(precision + might)
    ? `命中増加・クリティカル増加 各+${(precision / 10).toFixed(1)}% ／ 攻撃力増加 +${(might / 10).toFixed(1)}%`
    : '正確と威力は0以上の整数で入力してください。';
}

function updateComparison() {
  const before = readValue('before-damage') / readValue('before-time');
  const after = readValue('after-damage') / readValue('after-time');
  const change = (after / before - 1) * 100;
  const output = document.getElementById('comparison');
  if (!Number.isFinite(change) || !Number.isFinite(before)) {
    output.value = '4項目を入力してください。秒数と変更前のダメージには正の値が必要です。';
    return;
  }
  output.value = `変更前 ${numberFormat.format(before)} → 変更後 ${numberFormat.format(after)} DPS（${change > 0 ? '+' : ''}${change.toFixed(2)}%）`;
}

function updateShare() {
  const total = readValue('total');
  const extra = readValue('extra');
  document.getElementById('share').value = extra <= total
    ? `多段ヒットの割合 ${(extra / total * 100).toFixed(2)}%`
    : '総ダメージは1以上、多段ヒット分は0から総ダメージまでの範囲で入力してください。';
}

function updateResults() {
  updateBonuses();
  updateShare();
  updateComparison();
}

calculator.addEventListener('input', updateResults);
updateResults();
