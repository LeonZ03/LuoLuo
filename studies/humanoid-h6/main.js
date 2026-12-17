import cage from '../../docs/model-review/humanoid-h6/shoulder-cage.json';
import { showStudy } from '../model-viewer.js';
import { angles, center, span } from '../../docs/model-review/humanoid-h6/build-report.json';

showStudy({angles, center, span}, {
  label: '猛虎王人形全身三维模型', crop: [222,0], pixelsPerUnit: 100,
  cage, width: 8.95, maxZoom: 12, pan: true,
  feet: [[-1.64,.36],[1.64,.36]],
  details: {
    head:  {target: [0,8.2,.12], zoom: 6.6},
    shoulder: {target: [1.71,7.51,-.14], zoom: 3.48},
    chest: {target: [0,6.88,.25], zoom: 2.08},
    hand:  {target: [2.84,4.33,.25], zoom: 2.85},
    mount: {target: [0,5.75,-1.27], zoom: 3.45},
    legs:  {target: [0,1.86,0], zoom: 1.98}
  }
});
