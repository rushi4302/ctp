# References

Accessed 7 December 2026 where a web source is cited. Bibliographic statements below are limited to traceable sources. Dataset licenses are not inferred from paper citations; check the exact dataset release and its bundled license before redistribution.

1. Redmon, J., Divvala, S., Girshick, R., & Farhadi, A. (2016). You Only Look Once: Unified, Real-Time Object Detection. *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)*, 779–788. https://doi.org/10.1109/CVPR.2016.91

2. Conneau, A., Khandelwal, K., Goyal, N., Chaudhary, V., Wenzek, G., Guzmán, F., Grave, E., Ott, M., Zettlemoyer, L., & Stoyanov, V. (2020). Unsupervised Cross-lingual Representation Learning at Scale. *Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics*, 8440–8451. https://doi.org/10.18653/v1/2020.acl-main.747. [ACL Anthology](https://aclanthology.org/2020.acl-main.747/)

3. Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. *Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing and the 9th International Joint Conference on Natural Language Processing (EMNLP-IJCNLP)*, 3982–3992. https://doi.org/10.18653/v1/D19-1410. [ACL Anthology](https://aclanthology.org/D19-1410/)

4. Ultralytics. (2023–). *Ultralytics YOLOv8 documentation*. https://docs.ultralytics.com/models/yolov8/ . The project used the locally installed Ultralytics 8.3.0 package. The documentation describes the product/tooling; it is not a peer-reviewed claim about this project's measured performance. See the official [license information](https://www.ultralytics.com/license) before distribution or deployment.

5. Roboflow Universe contributor `abhay-tko6t`. (2025-09-16 export metadata). *civic_issues_v1-dc7ae, Version 1, YOLOv8 export*. Dataset source URL recorded in the bundled `README.dataset.txt`: https://universe.roboflow.com/abhay-tko6t/civic_issues_v1-dc7ae . The bundled dataset metadata states CC BY 4.0. This paper's counts are from local inspection of the downloaded export, not counts asserted by the source website.

6. Creative Commons. (2013). *Attribution 4.0 International (CC BY 4.0)*. https://creativecommons.org/licenses/by/4.0/ . The dataset's bundled license label is reported as found; users should retain source attribution and the supplied license notice when sharing applicable copies or adaptations.

7. Singha, G. (2026). *FloodDET* (Version 2). Mendeley Data. https://doi.org/10.17632/px48m7vwvf.2 . The dataset record describes pixel-level re-annotations in COCO JSON format and lists CC BY 4.0. It is a reviewed candidate only and was not included in this project's training corpus.

8. Proença, P. F., & Simões, P. (2020). TACO: Trash Annotations in Context for Litter Detection. *arXiv preprint arXiv:2003.06975*. https://arxiv.org/abs/2003.06975 . TACO image provenance and licensing must be assessed at image level; the paper does not establish blanket reuse rights for every image.

9. Moschos, I., et al. (2023). StreetScouting: A mobile crowdsourcing system for monitoring street lighting infrastructure. *Data in Brief, 48*, 109042. https://doi.org/10.1016/j.dib.2023.109042 . Dataset record: https://zenodo.org/records/7564876 . This dataset is a candidate for lighting-infrastructure localization, not a labeled dataset of failed streetlights; it was not merged into the current model.

10. TensorFlow. *LiteRT / TensorFlow Lite documentation*. https://ai.google.dev/edge/litert . Documentation for the runtime family used by the existing project model; no accuracy property is inferred from the documentation.

11. OpenCV. *OpenCV documentation*. https://docs.opencv.org/ . The local image-validation scripts use installed image libraries; the source is included as implementation documentation, not as an empirical result.

12. Mandhati, S. R., Deshapriya, N. L., Mendis, C. L., Gunasekara, K., Yrle, F., Chaksan, A., & Sanjeev, S. (2024). *pLitterStreet: Street Level Plastic Litter Detection and Mapping*. arXiv:2401.14719. https://doi.org/10.48550/arXiv.2401.14719 . Dataset record: https://doi.org/10.5281/zenodo.8288500 . The paper describes more than 13,000 annotated images. The dataset license was not verified from the retrieved page metadata, and no archive was acquired for this experiment.

## Dataset and implementation provenance notes

- Local dataset counts, class distribution, image dimensions, label checks, duplicate checks, and training/evaluation values are measured outputs produced by this repository's scripts. The repository report identifies commands and output artifacts.
- No source is cited as proof of this project's measured model performance.
- `ai/yolov8n.pt` is an initialization checkpoint already in the repository. It is not cited as a custom civic model.
- Dataset candidate references do not imply that the candidate data was acquired or used.
