import { showStudy } from '../model-viewer.js';
import { angles, center, span } from '../../docs/model-review/head-h6/build-report.json';

showStudy({angles, center, span}, {
  label: '猛虎王头部三维模型', crop: [46.5,44], pixelsPerUnit: 170
});
